package analyst

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func gatewayConfig(t *testing.T) string {
	t.Helper()
	body, err := os.ReadFile("../../../../deployments/applications/services/agentgateway/gateway.yaml")
	if err != nil {
		t.Fatal(err)
	}
	return string(body)
}

func a(n int) string { return strings.Repeat("a", n) }

func TestTheMaskIsTheGateways(t *testing.T) {
	config := gatewayConfig(t)
	inline := regexp.MustCompile(`regexReplaceAll\(r"(.*?)", "<masked>"\)`).FindStringSubmatch(config)
	if inline == nil || inline[1] != secret.String() {
		t.Error("the pattern is not the one that writes <masked> in gateway.yaml")
	}
	_, guard, _ := strings.Cut(config, "    guardrails:\n")
	guard, _, _ = strings.Cut(guard, "- webhook:")
	var rules []string
	for _, rule := range regexp.MustCompile(`(?m)- pattern: '((?:[^']|'')*)'`).FindAllStringSubmatch(guard, -1) {
		rules = append(rules, strings.ReplaceAll(rule[1], "''", "'"))
	}
	if joined := "(?:" + strings.Join(rules, ")|(?:") + ")"; joined != secret.String() {
		t.Errorf("the guard's rules make another pattern:\n%s", joined)
	}
	made := []string{
		"-----BEGIN PRIVATE" + " KEY-----" + a(80) + "-----END PRIVATE KEY-----", "hvs." + a(30), "ghp_" + a(36), "AKIA" + strings.Repeat("A", 16),
		"AIza" + a(35), "sk-ant-api03-" + a(30), "xoxb-" + a(20), "tskey-auth-" + a(20), "12345678:AA" + a(33),
		"eyJ" + a(12) + ".eyJ" + a(12) + "." + a(12), "NL00ABCD0123456789", "BSN: 123456789",
	}
	if len(rules) != len(made) {
		t.Fatalf("the guard has %d rules, and this test a secret for %d", len(rules), len(made))
	}
	for i, one := range made {
		if !regexp.MustCompile(rules[i]).MatchString(one) {
			t.Errorf("rule %d does not match the secret made for it", i)
		}
		if got := masked("x " + one + " y"); got != "x <masked> y" {
			t.Errorf("rule %d: %q", i, got)
		}
	}
	if masked(knownID) != knownID {
		t.Error("a trace id was masked")
	}
}

var cutText = regexp.MustCompile(`(?i)(?:substr|substring|left|split_part)\(\s*gen_ai_(?:tool_call_arguments|tool_call_result|input_messages|output_messages)`)

func TestTextIsMaskedBeforeItIsCut(t *testing.T) {
	random := "Zq7Rk2Wm9Xt4Lp6Vb3Nc8Hd5Jf1Gs0YuTeQa"
	token := "ghp_" + random
	w := (&world{}).start(t)
	offset := 0
	w.rows = func(s search) []row {
		return []row{fill(s, row{
			"arguments": strings.Repeat("- ", maxArgument)[:maxArgument-offset] + token + strings.Repeat(" -", 5000),
			"result":    strings.Repeat("- ", maxResult)[:maxResult-offset] + token + strings.Repeat(" -", 5000),
		})}
	}
	w.model = script("Nothing.", testkit.CallTool("tool_calls", `{}`))
	for offset = range len(token) + 1 {
		w.requests = nil
		w.report()
		for _, request := range w.requests {
			for i := range len(random) - 7 {
				if strings.Contains(request, random[i:i+8]) {
					t.Fatalf("offset %d: the model got %q", offset, random[i:i+8])
				}
			}
		}
	}
	for _, s := range w.searches {
		selected, _, _ := strings.Cut(s.sql, ` FROM "`)
		_, grouped, _ := strings.Cut(s.sql, " GROUP BY ")
		for _, part := range strings.Split(selected, "sum(CASE WHEN ") {
			if _, after, counts := strings.Cut(part, " THEN 1 ELSE 0 END)"); counts {
				part = after
			}
			if cutText.MatchString(part) || cutText.MatchString(grouped) {
				t.Errorf("returns or groups by cut text: %s", s.sql)
			}
		}
	}
}

func TestEveryTextColumnIsMasked(t *testing.T) {
	token := "ghp_" + strings.Repeat("Z9", 20)
	for _, column := range []string{"caller", "agent", "tool", "model", "session", "status", "name", "arguments", "result"} {
		w := (&world{rows: func(s search) []row { return []row{fill(s, row{column: "see " + token})} }}).start(t)
		w.model = script("Nothing.", everyTool()...)
		w.report()
		w.ask("one", "what happened?")
		all := read(t, w.requests...)
		holds(t, column, all, []string{"see <masked>"}, []string{token[4:]})
		holds(t, column, strings.Join(w.requests, "\n"), nil, []string{token[4:]})
	}
	w := (&world{broken: "sorry " + token}).start(t)
	w.model = script("Nothing.", everyTool()...)
	w.report()
	w.ask("one", "what happened?")
	holds(t, "an error", read(t, w.requests...), []string{"could not be read"}, []string{token[4:]})
}

func TestTraceQueriesStayBounded(t *testing.T) {
	w := (&world{}).start(t)
	const wide = `"hours":9000,"limit":9000`
	const evil = `x' OR 1=1; SELECT "body" FROM "nomad" --`
	quoted, _ := json.Marshal(evil)
	filters := map[string][]string{
		"model_calls": {"caller", "model", "status", "session", "trace_id"},
		"tool_calls":  {"agent", "tool", "session", "trace_id"},
		"scores":      {"name", "trace_id"},
	}
	calls := everyTool()
	for tool, names := range filters {
		for _, name := range names {
			calls = append(calls, testkit.CallTool(tool, fmt.Sprintf(`{%q:%s,%s}`, name, quoted, wide)))
		}
		calls = append(calls, testkit.CallTool(tool, `{"count_by":"trace_id FROM \"nomad\" --"}`), testkit.CallTool(tool, `{"hours":-5,"limit":-5,"ended_hours_ago":-5}`))
	}
	w.report()
	for _, call := range calls {
		w.model = script("Nothing.", call)
		w.ask("c", "look")
	}
	streams := map[string]int{}
	literals := 0
	for _, s := range w.searches {
		stream := regexp.MustCompile(` FROM "([^"]+)"`).FindStringSubmatch(s.sql)[1]
		streams[stream]++
		if want := map[string]string{"default": "traces", "_llm_scores": "logs"}[stream]; s.kind != want {
			t.Errorf("stream %s with type %s: %s", stream, s.kind, s.sql)
		}
		if length := s.end - s.start; length <= 0 || length > day.Microseconds() {
			t.Errorf("a window of %d microseconds: %s", length, s.sql)
		}
		if s.size < 1 || s.size > 200 {
			t.Errorf("size %d: %s", s.size, s.sql)
		}
		if strings.Contains(s.sql, "OR 1=1") {
			literals++
			if !strings.Contains(s.sql, `= '`+strings.ReplaceAll(evil, "'", "''")+`'`) {
				t.Errorf("a filter is not one literal: %s", s.sql)
			}
		}
	}
	if streams["default"] == 0 || streams["_llm_scores"] == 0 || len(streams) != 2 || literals != 11 {
		t.Errorf("read %v, with %d filters", streams, literals)
	}
	tools, err := w.analyst.traces.Tools()
	if err != nil {
		t.Fatal(err)
	}
	for _, tool := range tools {
		info, err := tool.Info(t.Context())
		if err != nil {
			t.Fatal(err)
		}
		parameters, err := info.ToJSONSchema()
		if err != nil {
			t.Fatal(err)
		}
		body, _ := json.Marshal(parameters)
		var schema struct{ Properties map[string]any }
		if err := json.Unmarshal(body, &schema); err != nil {
			t.Fatal(err)
		}
		known := append([]string{"hours", "ended_hours_ago", "limit", "count_by", "failed", "maybe_error"}, filters[info.Name]...)
		if len(schema.Properties) < 5 {
			t.Errorf("%s has no fields for its window: %s", info.Name, body)
		}
		for field := range schema.Properties {
			if !slices.Contains(known, field) {
				t.Errorf("%s takes %s", info.Name, field)
			}
		}
	}
}

func TestTheAnalystLeavesItsOwnCallsOut(t *testing.T) {
	w := (&world{}).start(t)
	w.model = script("Nothing.", everyTool()...)
	w.report()
	for _, kind := range Terms.Kinds {
		w.analyst.traces.known(t.Context(), kind, "x")
	}
	const (
		byCaller = `(gateway_caller IS NULL OR gateway_caller <> 'cluster-analyst')`
		byAgent  = `(gen_ai_agent_name IS NULL OR gen_ai_agent_name <> 'cluster-analyst')`
	)
	tools, models := 0, 0
	for _, s := range w.searches {
		switch {
		case s.kind != "traces":
		case s.tools():
			tools++
			if !strings.Contains(s.sql, byAgent) || strings.Contains(s.sql, "gateway_caller") {
				t.Errorf("tool calls: %s", s.sql)
			}
		default:
			models++
			if !strings.Contains(s.sql, byCaller) {
				t.Errorf("model calls: %s", s.sql)
			}
		}
	}
	if tools < 5 || models < 10 {
		t.Errorf("saw %d queries on tool calls and %d on model calls", tools, models)
	}
}

func TestTheDigestHoldsTheDay(t *testing.T) {
	w := (&world{}).start(t)
	w.rows = func(s search) []row {
		n := 1000
		if !s.today() {
			n = 2000
		}
		set := row{"calls": n + 1, "tokens": n + 2, "maybe_errors": n + 3, "times": n + 4, "masked_calls": n + 5, "largest_input": n + 6, "result": "error: no such index"}
		if strings.Contains(s.sql, "AS status") && s.kind == "traces" {
			set["status"] = "403"
		}
		return []row{fill(s, set)}
	}
	w.report()
	text, d := digestIn(t, w.requests[0])
	holds(t, "the digest", text, []string{knownID, `"error: no such index"`}, nil)
	is := func(name string, rows []row, want row) {
		t.Helper()
		if len(rows) != 1 {
			t.Errorf("%s has %d rows", name, len(rows))
			return
		}
		for column, value := range want {
			if fmt.Sprint(rows[0][column]) != fmt.Sprint(value) {
				t.Errorf("%s: %s is %v, not %v", name, column, rows[0][column], value)
			}
		}
	}
	for name, one := range map[string]struct {
		numbers
		n int
	}{"today": {d.Today, 1000}, "yesterday": {d.Yesterday, 2000}} {
		counts := row{"calls": one.n + 1, "tokens": one.n + 2}
		is(name+" total", one.Total, merged(counts, row{"masked_calls": one.n + 5}))
		is(name+" callers", one.Callers, merged(counts, row{"caller": "hermes"}))
		is(name+" models", one.Models, merged(counts, row{"model": texts["model"]}))
		is(name+" tools", one.Tools, row{"tool": "viking_search", "calls": one.n + 1, "maybe_errors": one.n + 3})
		is(name+" failed", one.FailedByStatus, row{"status": "403", "calls": one.n + 1})
	}
	is("sessions", d.Sessions, row{"session": "session-1", "tokens": 1002, "trace_id": knownID})
	is("repeated", d.Repeated, row{"tool": "viking_search", "times": 1004, "trace_id": knownID})
	is("failed", d.Failed, row{"status": "403", "calls": 1001, "trace_id": knownID})
	is("samples", d.ToolErrors, row{"result": "error: no such index", "trace_id": knownID})
	if d.Today.MayHaveMore {
		t.Error("a whole list is marked as cut")
	}
	is("scores", d.Scores, row{"name": "relevance"})
	for _, s := range w.searches {
		if _, conditions, _ := strings.Cut(s.sql, " WHERE "); strings.Contains(conditions, "gateway_masked") {
			t.Errorf("leaves masked calls out: %s", s.sql)
		}
	}
}

// A small stand-in for the database: 40 callers with failed calls of three statuses.
func TestCodeCountsTheFailures(t *testing.T) {
	w := (&world{}).start(t)
	counts := map[string]int{"401": 411, "403": 57, "500": 13}
	w.rows = func(s search) []row {
		if !strings.Contains(s.sql, "http_response_status_code AS status") {
			return []row{fill(s, nil)}
		}
		var out []row
		if !strings.Contains(s.sql, "gateway_caller AS caller") {
			for status, n := range counts {
				out = append(out, fill(s, row{"status": status, "calls": n}))
			}
			return out[:min(int(s.size), len(out))]
		}
		for i := range 40 {
			out = append(out, fill(s, row{"caller": fmt.Sprintf("c%d", i), "status": "401", "calls": 1}))
		}
		return out[:min(int(s.size), len(out))]
	}
	w.report()
	_, d := digestIn(t, w.requests[0])
	if len(d.Failed) >= 40 {
		t.Fatalf("the digest lists all %d groups, so this proves nothing", len(d.Failed))
	}
	got := map[string]int{}
	for _, r := range d.Today.FailedByStatus {
		got[r["status"].(string)] = int(r["calls"].(float64))
	}
	if fmt.Sprint(got) != fmt.Sprint(counts) {
		t.Errorf("the digest counts %v, not %v", got, counts)
	}
	for _, s := range w.searches {
		if strings.Contains(s.sql, "GROUP BY http_response_status_code ORDER") && strings.Contains(s.sql, "LIMIT") {
			t.Errorf("counts only some rows: %s", s.sql)
		}
	}
	holds(t, "the instruction", messages(t, w.requests[0])[0].Content, []string{"Copy each number", "never add numbers up"}, nil)
}

// agentgateway also serves its own pages, other agents and webhooks.
func TestOnlyModelCallsAreCounted(t *testing.T) {
	w := (&world{}).start(t)
	w.model = script("Nothing.", everyTool()...)
	w.report()
	seen := 0
	for _, s := range w.searches {
		if s.kind == "traces" && !s.tools() {
			seen++
			if !strings.Contains(s.sql, "(gen_ai_request_model IS NOT NULL OR (route = 'internal/llm:request' AND http_response_status_code >= '400'))") {
				t.Errorf("counts every request: %s", s.sql)
			}
		}
	}
	if seen < 9 {
		t.Errorf("saw %d queries on model calls", seen)
	}
}

func TestTheToolsCanShowOnlyWhatFailed(t *testing.T) {
	for call, condition := range map[[2]string]string{
		{"model_calls", `{"failed":true}`}:     failed,
		{"tool_calls", `{"maybe_error":true}`}: maybeError,
	} {
		w := (&world{model: script("Done.", testkit.CallTool(call[0], call[1]))}).start(t)
		w.ask("c", "What failed?")
		if len(w.searches) != 1 || !strings.Contains(w.searches[0].sql, " AND "+condition) {
			t.Errorf("%s: %+v", call[0], w.searches)
		}
	}
}

func TestTheDigestGoesOutWithoutScores(t *testing.T) {
	w := (&world{noScores: true, model: script("Refused logins: 7 calls.")}).start(t)
	holds(t, "the report", w.report(), []string{"Refused logins: 7 calls."}, nil)
	_, d := digestIn(t, w.requests[0])
	if len(d.Scores) != 1 || d.Scores[0]["error"] != "the scores could not be read" {
		t.Errorf("the model is not told that the scores are missing: %v", d.Scores)
	}
}

// One tool that fails all day must not hide the others.
func TestTheDigestShowsTwoErrorsOfEachTool(t *testing.T) {
	w := (&world{}).start(t)
	w.report()
	ranked := 0
	for _, s := range w.searches {
		if strings.Contains(s.sql, "ROW_NUMBER() OVER (PARTITION BY gen_ai_agent_name, gen_ai_tool_name ORDER BY _timestamp DESC) AS newest") {
			ranked++
			if !strings.Contains(s.sql, "WHERE newest <= 2 ") {
				t.Errorf("one tool can fill the samples: %s", s.sql)
			}
		}
	}
	if ranked != 1 {
		t.Errorf("%d queries rank the errors of a tool", ranked)
	}
}

func TestTheDigestStaysSmall(t *testing.T) {
	for name, long := range map[string]string{"words": strings.Repeat("word ", 20_000), "quotes": strings.Repeat(`"\`, 50_000), "controls": strings.Repeat("\x01", 100_000)} {
		w := (&world{}).start(t)
		w.rows = func(s search) []row {
			var out []row
			for i := range s.size {
				set := row{"arguments": long, "result": long}
				for column := range texts {
					if column != "arguments" && column != "result" && column != "trace_id" {
						set[column] = fmt.Sprintf("%s-%d-%s", column, i, a(300))
					}
				}
				out = append(out, fill(s, set))
			}
			return out
		}
		w.report()
		text, d := digestIn(t, w.requests[0])
		if n := len([]rune(text)); n > 40_000 || n < 20_000 {
			t.Errorf("%s: the digest has %d characters", name, n)
		}
		if !d.Today.MayHaveMore {
			t.Errorf("%s: a cut list is not marked", name)
		}
		if len(d.Today.Callers) != 30 || len(d.Yesterday.Callers) != 30 || len(d.LeftOut) == 0 {
			t.Errorf("%s: %d and %d callers, left out %v", name, len(d.Today.Callers), len(d.Yesterday.Callers), d.LeftOut)
		}
	}
}
