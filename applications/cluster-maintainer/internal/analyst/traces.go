package analyst

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"regexp"
	"strings"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/shown"
)

// secret is the pattern agentgateway masks prompts with, character for character
// (deployments/applications/services/agentgateway/gateway.yaml). A trace holds the call
// as the caller sent it. The gateway masks this program's own calls too, but nothing here
// checks that it does, and neither knows more than these formats.
var secret = regexp.MustCompile(`(?:-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----[^\x22]{64,}?-----END[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----)|(?:hv[sbr]\.[A-Za-z0-9_-]{24,})|(?:(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{82}))|(?:(?:(?:AKIA|ASIA)[A-Z2-7]{16}\b|(?i:secret_?access_?key)[ =:']{1,4}[A-Za-z0-9/+]{40}))|(?:(?:AIza[A-Za-z0-9_-]{35}|AQ\.[A-Za-z0-9_-]{40,}))|(?:sk-(?:ant-[a-z]+[0-9]{2}-[A-Za-z0-9_-]{20,}|or-v1-[0-9a-f]{64}|[A-Za-z0-9_-]{20,}T3BlbkFJ[A-Za-z0-9_-]{20,}))|(?:(?:xox[abeoprs]|xapp)-[A-Za-z0-9-]{10,})|(?:tskey-[a-z]+-[A-Za-z0-9-]{10,})|(?:[0-9]{8}:AA[A-Za-z0-9_-]{33})|(?:eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})|(?:NL[0-9]{2} ?[A-Z]{4} ?[0-9]{4} ?[0-9]{4} ?[0-9]{2}\b)|(?:(?i)(?:bsn|burgerservicenummer)\b(?:[^0-9\n\x22\\]|\\+t){0,20}[0-9]{9}\b)`)

func masked(text string) string { return secret.ReplaceAllString(text, "<masked>") }

const (
	day         = 24 * time.Hour
	maxRows     = 200
	maxName     = 120 // characters of a name or an id
	maxArgument = 200
	maxResult   = 400
)

// The traces stream has a row per request to agentgateway and a row per tool call. Only
// the first has gateway_caller, and a request that was refused may lack it. Requests to
// its pages, to other agents and to webhooks are no model calls. One to a model that was
// refused names no model, so its route tells.
const (
	modelCalls = `(gen_ai_request_model IS NOT NULL OR (route = 'internal/llm:request' AND ` + failed + `)) AND http_response_status_code IS NOT NULL AND (gateway_caller IS NULL OR gateway_caller <> '` + Name + `')`
	toolCalls  = `gen_ai_operation_name = 'execute_tool' AND (gen_ai_agent_name IS NULL OR gen_ai_agent_name <> '` + Name + `')`

	failed = `http_response_status_code >= '400'`
	// A tool has no status, so this is a guess, which the digest calls maybe_errors.
	maybeError = `lower(substr(gen_ai_tool_call_result, 1, 300)) LIKE '%error%'`
)

type row = map[string]any

// traces reads OpenObserve.
type traces struct{ openObserve api.API }

// window is at most a day long and ends some time before now.
type window struct {
	end    time.Time
	length time.Duration
}

func lastDay(before time.Duration) window { return window{time.Now().Add(-before), day} }

// calls runs sql on the traces, and scores on what evaluations gave them.
func (t traces) calls(ctx context.Context, sql string, in window, rows int) ([]row, error) {
	return t.search(ctx, "traces", sql, in, rows)
}

func (t traces) scores(ctx context.Context, sql string, in window, rows int) ([]row, error) {
	return t.search(ctx, "logs", sql, in, rows)
}

// ask decodes the answer to sql into out. Nothing in it is masked.
func (t traces) ask(ctx context.Context, kind, sql string, in window, rows int, out any) error {
	body, err := json.Marshal(map[string]any{"query": map[string]any{
		"sql": sql, "start_time": in.end.Add(-min(in.length, day)).UnixMicro(), "end_time": in.end.UnixMicro(),
		"from": 0, "size": min(max(rows, 1), maxRows),
	}})
	if err != nil {
		return err
	}
	if err := t.openObserve.Post(ctx, "/_search?type="+kind, body, http.StatusOK, out); err != nil {
		// The answer can quote a trace, and it was cut before anything masked it.
		status, _, _ := strings.Cut(err.Error(), ":")
		slog.Error("traces not read", "status", masked(status), "sql", sql)
		if !strings.HasPrefix(status, "HTTP ") {
			status = "no answer"
		}
		return errors.New("OpenObserve could not be read: " + status)
	}
	return nil
}

// search masks every text before it shortens it: half a secret has no known form.
func (t traces) search(ctx context.Context, kind, sql string, in window, rows int) ([]row, error) {
	var out struct{ Hits []row }
	if err := t.ask(ctx, kind, sql, in, rows, &out); err != nil {
		return nil, err
	}
	for _, hit := range out.Hits {
		for column, value := range hit {
			text, ok := value.(string)
			if !ok {
				continue
			}
			text = masked(text)
			switch column {
			case "trace_id":
				idsIn(ctx).add(text)
			case "arguments", "result":
				text = clip(text, map[string]int{"arguments": maxArgument, "result": maxResult}[column])
				shown.By(ctx).Add(text)
			default:
				text = clip(text, maxName)
			}
			hit[column] = text
		}
		if micros, ok := hit["_timestamp"].(float64); ok {
			hit["time"] = time.UnixMicro(int64(micros)).UTC().Format(time.RFC3339)
			delete(hit, "_timestamp")
		}
	}
	return out.Hits, nil
}

func clip(text string, most int) string {
	if runes := []rune(text); len(runes) > most {
		return string(runes[:most]) + " [cut]"
	}
	return text
}

func quote(s string) string { return "'" + strings.ReplaceAll(s, "'", "''") + "'" }

// known returns nil when the traces of the last three days hold this agent, tool or model.
func (t traces) known(ctx context.Context, kind, name string) error {
	type place struct{ rows, column string }
	places := map[string][]place{
		"agent": {{modelCalls, "gateway_caller"}, {toolCalls, "gen_ai_agent_name"}},
		"tool":  {{toolCalls, "gen_ai_tool_name"}},
		"model": {{modelCalls, "gen_ai_request_model"}},
	}[kind]
	var failure error
	for back := range 3 {
		for _, p := range places {
			sql := fmt.Sprintf(`SELECT trace_id FROM "default" WHERE %s AND %s = %s`, p.rows, p.column, quote(name))
			hits, err := t.calls(ctx, sql, lastDay(time.Duration(back)*day), 1)
			if len(hits) > 0 {
				return nil
			}
			failure = cmp.Or(failure, err)
		}
	}
	if failure != nil {
		return fmt.Errorf("could not check that %s:%s exists: %w", kind, name, failure)
	}
	return fmt.Errorf("%s:%s may not exist: it is not in the traces of the last three days. Use its exact name", kind, name)
}
