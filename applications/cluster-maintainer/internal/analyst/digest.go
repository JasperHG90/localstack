package analyst

import (
	"bytes"
	"context"
	"encoding/json"
	"strings"
	"time"
	"unicode/utf8"
)

const maxDigest = 40_000 // characters, without the earlier reports

// numbers are one day's counts. Code makes all of them: the model miscounts when it
// has to add rows up (spike:trace-analyst/2).
type numbers struct {
	Total          []row `json:"total"`
	FailedByStatus []row `json:"failed_calls_by_status"`
	Callers        []row `json:"callers"`
	Models         []row `json:"models"`
	Tools          []row `json:"tools"`
	// A tool or caller that is missing from a cut list is not gone.
	MayHaveMore bool `json:"a_list_is_cut,omitempty"`
}

// digest is what the model gets of a day.
type digest struct {
	Until      string  `json:"until"`
	Today      numbers `json:"today"`
	Yesterday  numbers `json:"yesterday"`
	Failed     []row   `json:"failed_calls"`
	Sessions   []row   `json:"largest_sessions"`
	Repeated   []row   `json:"repeated_tool_calls"`
	ToolErrors []row   `json:"tool_error_samples"`
	Scores     []row   `json:"scores"`
	// Of the calls that the traces show for the caller openobserve.
	OwnCalls *int           `json:"calls_of_openobserve_made_for_your_experiments,omitempty"`
	LeftOut  map[string]int `json:"rows_left_out,omitempty"`
}

const (
	callSums = `count(*) AS calls, sum(CASE WHEN ` + failed + ` THEN 1 ELSE 0 END) AS failed, sum(gen_ai_usage_total_tokens) AS tokens, round(max(duration) / 1000000.0, 1) AS slowest_seconds`
	toolSums = `count(*) AS calls, sum(CASE WHEN ` + maybeError + ` THEN 1 ELSE 0 END) AS maybe_errors`
)

func (t traces) numbers(ctx context.Context, in window) (numbers, error) {
	var out numbers
	for _, q := range []struct {
		into *[]row
		sql  string
		rows int
	}{
		{&out.Total, `SELECT ` + callSums + `, sum(CASE WHEN gateway_masked = 'true' THEN 1 ELSE 0 END) AS masked_calls FROM "default" WHERE ` + modelCalls, 1},
		{&out.FailedByStatus, `SELECT http_response_status_code AS status, count(*) AS calls FROM "default" WHERE ` + modelCalls + ` AND ` + failed + ` GROUP BY http_response_status_code ORDER BY calls DESC`, 30},
		{&out.Callers, `SELECT gateway_caller AS caller, ` + callSums + ` FROM "default" WHERE ` + modelCalls + ` GROUP BY gateway_caller ORDER BY tokens DESC NULLS LAST`, 30},
		{&out.Models, `SELECT gen_ai_request_model AS model, ` + callSums + ` FROM "default" WHERE ` + modelCalls + ` GROUP BY gen_ai_request_model ORDER BY tokens DESC NULLS LAST`, 30},
		{&out.Tools, `SELECT gen_ai_agent_name AS agent, gen_ai_tool_name AS tool, ` + toolSums + ` FROM "default" WHERE ` + toolCalls + ` GROUP BY gen_ai_agent_name, gen_ai_tool_name ORDER BY maybe_errors DESC, calls DESC`, 60},
	} {
		rows, err := t.calls(ctx, q.sql, in, q.rows)
		if err != nil {
			return out, err
		}
		*q.into = rows
		out.MayHaveMore = out.MayHaveMore || q.rows > 1 && len(rows) == q.rows
	}
	return out, nil
}

// digest reads the last 24 hours, and the counts of the 24 before.
func (t traces) digest(ctx context.Context, own *budget) (string, error) {
	today, yesterday := lastDay(0), lastDay(day)
	out := digest{Until: today.end.UTC().Format(time.RFC3339), LeftOut: map[string]int{}}
	var err error
	if out.Today, err = t.numbers(ctx, today); err != nil {
		return "", err
	}
	if out.Yesterday, err = t.numbers(ctx, yesterday); err != nil {
		return "", err
	}
	for _, q := range []struct {
		into *[]row
		sql  string
		rows int
	}{
		{&out.Failed, `SELECT gateway_caller AS caller, gen_ai_request_model AS model, http_response_status_code AS status, count(*) AS calls, max(trace_id) AS trace_id FROM "default" WHERE ` + modelCalls + ` AND ` + failed + ` GROUP BY gateway_caller, gen_ai_request_model, http_response_status_code ORDER BY calls DESC`, 15},
		{&out.Sessions, `SELECT gen_ai_conversation_id AS session, gateway_caller AS caller, count(*) AS calls, sum(gen_ai_usage_total_tokens) AS tokens, max(gen_ai_usage_input_tokens) AS largest_input, max(trace_id) AS trace_id FROM "default" WHERE ` + modelCalls + ` AND gen_ai_conversation_id IS NOT NULL GROUP BY gen_ai_conversation_id, gateway_caller ORDER BY tokens DESC NULLS LAST`, 10},
		{&out.Repeated, `SELECT gen_ai_agent_name AS agent, gen_ai_tool_name AS tool, gen_ai_conversation_id AS session, gen_ai_tool_call_arguments AS arguments, count(*) AS times, max(trace_id) AS trace_id FROM "default" WHERE ` + toolCalls + ` GROUP BY gen_ai_agent_name, gen_ai_tool_name, gen_ai_conversation_id, gen_ai_tool_call_arguments HAVING count(*) >= 5 ORDER BY times DESC`, 12},
		// The newest of every tool first, so that one noisy tool does not hide the others.
		{&out.ToolErrors, `SELECT agent, tool, arguments, result, trace_id FROM (SELECT gen_ai_agent_name AS agent, gen_ai_tool_name AS tool, gen_ai_tool_call_arguments AS arguments, gen_ai_tool_call_result AS result, trace_id, ROW_NUMBER() OVER (PARTITION BY gen_ai_agent_name, gen_ai_tool_name ORDER BY _timestamp DESC) AS newest FROM "default" WHERE ` + toolCalls + ` AND ` + maybeError + `) WHERE newest <= 2 ORDER BY newest, agent, tool`, 12},
	} {
		if *q.into, err = t.calls(ctx, q.sql, today, q.rows); err != nil {
			return "", err
		}
	}
	scores := `SELECT name, status, count(*) AS scores, round(avg(value_numeric), 3) AS mean, max(value_numeric) AS highest FROM "_llm_scores" GROUP BY name, status ORDER BY scores DESC`
	if out.Scores, err = t.scores(ctx, scores, today, 40); err != nil {
		// The report on the traces is worth having without them.
		out.Scores = []row{{"error": "the scores could not be read"}}
	}
	if calls, err := own.since(today.end.Add(-today.length)); err == nil {
		out.OwnCalls = &calls
	}
	return out.fit()
}

// fit drops the least useful rows until the digest is small enough. It never drops
// the counts per caller.
func (d digest) fit() (string, error) {
	lists := []struct {
		name string
		rows *[]row
	}{
		{"tool_error_samples", &d.ToolErrors}, {"scores", &d.Scores}, {"yesterday.tools", &d.Yesterday.Tools}, {"repeated_tool_calls", &d.Repeated},
		{"today.tools", &d.Today.Tools}, {"largest_sessions", &d.Sessions}, {"yesterday.models", &d.Yesterday.Models}, {"failed_calls", &d.Failed}, {"today.models", &d.Today.Models},
	}
	for {
		text, err := compact(d)
		if err != nil || utf8.RuneCountInString(text) <= maxDigest || len(lists) == 0 {
			return text, err
		}
		if n := len(*lists[0].rows); n > 0 {
			*lists[0].rows = (*lists[0].rows)[:n-1]
			d.LeftOut[lists[0].name]++
			continue
		}
		lists = lists[1:]
	}
}

func compact(value any) (string, error) {
	var out bytes.Buffer
	encoder := json.NewEncoder(&out)
	encoder.SetEscapeHTML(false)
	err := encoder.Encode(value)
	return strings.TrimSpace(out.String()), err
}
