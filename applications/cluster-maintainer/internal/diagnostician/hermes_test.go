package diagnostician

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

// factGraph stands in for Grafeo. It holds facts and conversations.
type factGraph struct {
	facts    []Fact
	sessions map[string]string
}

func (g *factGraph) write(params map[string]any, statements ...string) error {
	if strings.Contains(strings.Join(statements, " "), "CREATE (:Fact") {
		g.facts = append(g.facts, Fact{
			ID: params["id"].(string), Text: params["text"].(string), Evidence: params["evidence"].(string),
			Fix: params["fix"].(string), About: params["about"].([]string),
		})
	}
	if messages, ok := params["messages"].(string); ok {
		g.sessions[params["key"].(string)] = messages
	}
	return nil
}

func (g *factGraph) read(query string, params map[string]any, out any) error {
	var rows any = []any{}
	switch {
	case strings.Contains(query, "f.evidence AS evidence"):
		rows = g.facts
	case strings.Contains(query, "(e:Entity {key: $key})"):
		rows = []any{map[string]any{"key": params["key"]}}
	case strings.Contains(query, "(s:Session {key: $key})"):
		if messages, ok := g.sessions[params["key"].(string)]; ok {
			rows = []any{map[string]string{"messages": messages}}
		}
	}
	body, err := json.Marshal(rows)
	if err != nil {
		return err
	}
	return json.Unmarshal(body, out)
}

func (*factGraph) close() error { return nil }

// diagnosis runs the real handler against a cluster with one log line and one Nomad
// event. The model makes calls, and then gives answer.
type diagnosis struct {
	line, event string
	fails       string // the body of every answer, with HTTP 500
	facts       []Fact
	calls       []string
	answer      string

	graph *factGraph
	model *testkit.FakeModel
	srv   *httptest.Server
}

var (
	readLogs   = testkit.CallTool("search_logs", `{"stream":"nomad"}`)
	readEvents = testkit.CallTool("nomad_status", `{"job":"web"}`)
)

func (d *diagnosis) start(t *testing.T) {
	t.Helper()
	cluster := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if d.fails != "" {
			http.Error(w, d.fails, http.StatusInternalServerError)
			return
		}
		var body any
		switch {
		case strings.HasSuffix(r.URL.Path, "/_search") && d.line == "":
			body = map[string]any{"hits": []any{}}
		case strings.HasSuffix(r.URL.Path, "/_search"):
			body = map[string]any{"hits": []any{map[string]any{"host": "radxa", "nomad_job": "web", "body": d.line}}}
		case strings.HasSuffix(r.URL.Path, "/query"):
			body = map[string]any{"data": map[string]any{"result": []any{map[string]any{"metric": map[string]string{"error": "the disk of tenant blue ran full"}}}}}
		default:
			body = []any{map[string]any{"ID": "a", "TaskStates": map[string]any{"web": map[string]any{"Events": []any{map[string]any{"Type": "Terminated", "DisplayMessage": d.event}}}}}}
		}
		json.NewEncoder(w).Encode(body)
	}))
	t.Cleanup(cluster.Close)
	d.graph = &factGraph{facts: d.facts, sessions: map[string]string{}}
	d.model = testkit.NewFakeModel(t, func(request string) string {
		if done := strings.Count(request, `"role":"tool"`); done < len(d.calls) {
			return d.calls[done]
		}
		content, _ := json.Marshal(d.answer)
		return fmt.Sprintf(`{"role":"assistant","content":%s}`, content)
	})
	d.srv = startWith(t, &Memory{graph: d.graph, export: filepath.Join(t.TempDir(), "facts.json")}, map[string]string{
		"MODEL_URL": d.model.URL + "/v1", "OPENOBSERVE_URL": cluster.URL, "NOMAD_URL": cluster.URL, "NOMAD_TOKEN_FILE": testkit.TokenFile(t, "n"),
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers+"\norchestrator:orchestrator-token-0123456789\nhermse:hermse-token-0123456789\nOperator:Operator-token-0123456789\noperator2:operator2-token-0123456789"),
	})
}

type answered struct {
	ID        string
	Artifacts []struct{ Parts []struct{ Text string } }
}

// ask returns the answer's text, and the whole reply.
func (d *diagnosis) ask(t *testing.T, caller string) (string, string, string) {
	t.Helper()
	code, body := testkit.RPC(t, d.srv, caller, "SendMessage", testkit.Question("why?"))
	var out struct{ Result struct{ Task answered } }
	if err := json.Unmarshal([]byte(body), &out); err != nil || code != http.StatusOK || len(out.Result.Task.Artifacts) == 0 {
		t.Fatalf("%s got %d %s", caller, code, body)
	}
	return out.Result.Task.Artifacts[0].Parts[0].Text, body, out.Result.Task.ID
}

func (d *diagnosis) hermes(t *testing.T) string {
	t.Helper()
	d.start(t)
	text, _, _ := d.ask(t, "hermes")
	return text
}

func holds(t *testing.T, name, text string, wanted, unwanted []string) {
	t.Helper()
	for _, want := range wanted {
		if !strings.Contains(text, want) {
			t.Errorf("%s: no %q in %q", name, want, text)
		}
	}
	for _, no := range unwanted {
		if strings.Contains(strings.ToLower(text), strings.ToLower(no)) {
			t.Errorf("%s: %q holds %q", name, text, no)
		}
	}
}

const (
	oomLine = "kernel: Out of memory: Killed process 4242 (web) total-vm:91234kB"
	good    = "Cause: The web job needs more than its limit allows.\nEvidence: " + oomLine + "\nNext step: Give it 128 MiB."
)

func TestHermesGetsTheCauseAndTheNextStep(t *testing.T) {
	d := &diagnosis{line: oomLine, calls: []string{readLogs}, answer: good}
	d.start(t)
	parts := []string{"The web job needs more than its limit allows.", "Give it 128 MiB."}
	private := []string{"4242 (web)", "Killed process", "Evidence"}
	_, body, id := d.ask(t, "hermes")
	holds(t, "hermes", body, parts, private)
	_, task := testkit.RPC(t, d.srv, "hermes", "GetTask", fmt.Sprintf(`{"id":%q}`, id))
	holds(t, "hermes later", task, parts, private)
	full, _, _ := d.ask(t, "operator")
	holds(t, "operator", full, append(parts, oomLine), nil)
	for _, want := range []string{"Cause:", "Evidence:", "Next step:"} {
		if !strings.Contains(d.model.Requests[0], want) {
			t.Errorf("the model is not told to write %q", want)
		}
	}
}

func TestOnlyTwoCallersGetTheFullAnswer(t *testing.T) {
	d := &diagnosis{line: oomLine, calls: []string{readLogs}, answer: good}
	d.start(t)
	for caller, full := range map[string]bool{"operator": true, "orchestrator": true, "hermes": false, "hermse": false, "Operator": false, "operator2": false} {
		if text, _, _ := d.ask(t, caller); strings.Contains(text, oomLine) != full {
			t.Errorf("%s got %q", caller, text)
		}
	}
}

func TestACopiedPartIsWithheldFromHermes(t *testing.T) {
	long := "level=error msg: the disk of tenant blue ran full at noon, giving up"
	token := "ghp_" + strings.Repeat("a1", 20)
	for name, c := range map[string]struct{ line, event, part string }{
		"five words in a row":      {long, "", "It says tenant blue ran full at the end"},
		"in other case":            {long, "", "It says TENANT Blue ran Full At the end"},
		"over a line break":        {"the disk of\ntenant blue\nran full", "", "disk of tenant blue ran, I think"},
		"over an escaped break":    {`{"msg":"the disk of\ntenant blue ran full"}`, "", "disk of tenant blue ran, I think"},
		"marked up":                {long, "", "the **disk of `tenant` blue** ran out"},
		"a whole short line":       {"password check failed", "", "The log has password check failed in it"},
		"a whole Nomad event":      {"", "volume not found", "Nomad says volume not found."},
		"five words of an event":   {"", "Exit Code: 137, Exit Message: killed by someone", "Exit code 137, exit message: killed"},
		"curly quotes":             {"password check failed", "", "It logs “password check failed” now"},
		"an ellipsis":              {"password check failed", "", "It logs password check failed… now"},
		"a dash":                   {"password check failed", "", "password check failed—again"},
		"no-break spaces":          {long, "", "disk\u00a0of\u00a0tenant\u00a0blue\u00a0ran"},
		"zero-width spaces":        {long, "", "disk\u200bof\u200btenant\u200bblue\u200bran"},
		"soft hyphens":             {long, "", "disk of ten\u00adant blue ran"},
		"spaces after colons":      {"level:error msg:disk user:bob path:data code:5", "", "level: error msg: disk user: bob"},
		"pairs copied as they are": {"at noon level:error msg:disk user:bob x", "", "level:error msg:disk user:bob"},
		"no spaces at all":         {"user;bob;login;refused;from;10.0.0.9;for;tenant", "", "user;bob;login;refused;from;10.0.0.9"},
		"hyphens for spaces":       {long, "", "the-disk of-tenant blue-ran"},
		"spaces for hyphens":       {"at noon the-disk of-tenant blue-ran full", "", "the disk of tenant blue ran"},
		"a long joined word":       {"at the-disk-of-tenant-blue now", "", "the-disk-of-tenant-blue"},
		"color codes":              {"\x1b[31mthe disk\x1b[0m of \x1b[1mten\x1b[0mant blue ran", "", "the disk of tenant blue ran"},
		"escaped color codes":      {`{"msg":"\u001b[31mthe disk\u001b[0m of tenant blue"}`, "", "the disk of tenant blue"},
		"JSON inside JSON":         {`{"a":"{\"msg\":\"the disk\\nof tenant\\nblue ran\"}"}`, "", "the disk of tenant blue ran"},
		"escaped letters":          {`{"msg":"the caf\u00e9 of tenant blue"}`, "", "the café of tenant blue"},
		"a secret":                 {"", "", "It uses " + token},
	} {
		calls := []string{readLogs, readEvents}
		d := &diagnosis{line: c.line, event: c.event, calls: calls, answer: "Cause: " + c.part + "\nEvidence: x\nNext step: Clean up."}
		holds(t, name+", as cause", d.hermes(t), []string{"Cause: withheld", "The operator can ask for it", "Next step: Clean up."}, []string{c.part})
		d = &diagnosis{line: c.line, event: c.event, calls: calls, answer: "Cause: Too much data.\nEvidence: x\nNext step: " + c.part}
		holds(t, name+", as next step", d.hermes(t), []string{"Cause: Too much data.", "Next step: withheld", "The operator can ask for it"}, []string{c.part})
	}
}

func TestTextCopiedFromAMetricIsWithheld(t *testing.T) {
	d := &diagnosis{calls: []string{testkit.CallTool("query_metrics", `{"query":"up"}`)}, answer: "Cause: The disk of tenant blue is it.\nEvidence: x\nNext step: Clean up."}
	holds(t, "a metric's label", d.hermes(t), []string{"Cause: withheld", "Next step: Clean up."}, []string{"tenant"})
}

func TestASmallOverlapStillReachesHermes(t *testing.T) {
	for name, c := range map[string]struct{ line, cause string }{
		"four words":          {oomLine, "It was out of memory: killed, then started again."},
		"a two-word line":     {"disk full", "I found the disk full."},
		"an address and port": {"dial 10.0.0.9:8080 from radxa failed", "It cannot dial 10.0.0.9:8080 from radxa."},
		"a time":              {"at 2026-12-26T10:00:00.123Z on radxa it stopped", "It broke at 2026-12-26T10:00:00.123Z on radxa."},
		"a long name":         {"on radxa-dragon-q6a job backup-postgres stopped", "Look at radxa-dragon-q6a job backup-postgres first."},
		"an allocation id":    {"alloc 11111111-aaaa-bbbb-cccc-555555555555 lost", "It is 11111111-aaaa-bbbb-cccc-555555555555 again."},
		"job and node":        {oomLine, "The job web on node radxa is too big."},
		"a tool's own words":  {"", "There were no lines match in this window, so the shipper may be down."},
	} {
		d := &diagnosis{line: c.line, calls: []string{readLogs}, answer: "Cause: " + c.cause + "\nEvidence: EVIDENCE\nNext step: Look."}
		holds(t, name, d.hermes(t), []string{c.cause, "Next step: Look."}, []string{"EVIDENCE"})
	}
}

func TestAnAnswerWithoutTheHeadingsIsWithheld(t *testing.T) {
	const cause, evidence, next = "Cause: ALPHA\n", "Evidence: BRAVO\n", "Next step: CHARLIE\n"
	for name, answer := range map[string]string{
		"no headings":         "ALPHA BRAVO CHARLIE",
		"no cause":            evidence + next,
		"no evidence":         cause + next,
		"no next step":        cause + evidence,
		"two causes":          cause + cause + evidence + next,
		"two evidences":       cause + evidence + evidence + next,
		"two next steps":      cause + evidence + next + next,
		"one in the evidence": cause + "Evidence: the log said next step: BRAVO\n" + next,
		"one on its own line": cause + "Evidence:\n## Next step\nBRAVO\n" + next,
		"another order":       next + cause + evidence,
	} {
		d := &diagnosis{answer: answer}
		holds(t, name, d.hermes(t), []string{"withheld", "The operator can ask for it"}, []string{"ALPHA", "BRAVO", "CHARLIE"})
	}
	for name, answer := range map[string]string{
		"bold":     "**Cause:** ALPHA\n\n**Evidence:** BRAVO\n\n**Next step:** CHARLIE",
		"headings": "## Cause\nALPHA\n## Evidence\nBRAVO\n## Next steps\nCHARLIE",
	} {
		d := &diagnosis{answer: answer}
		holds(t, name, d.hermes(t), []string{"Cause: ALPHA\n", "Next step: CHARLIE"}, []string{"BRAVO", "*", "#"})
	}
}

func TestHermesCannotAskAgainForWhatWasWithheld(t *testing.T) {
	answer := "Cause: Killed process 4242 (web) total-vm:91234kB\nEvidence: BRAVO\nNext step: Give it more."
	d := &diagnosis{line: oomLine, calls: []string{readLogs}, answer: answer}
	d.start(t)
	for _, caller := range []string{"hermes", "operator"} {
		first, _, _ := d.ask(t, caller)
		before := len(d.model.Requests)
		again, _, _ := d.ask(t, caller)
		if again != first {
			t.Errorf("%s got another answer the second time: %q", caller, again)
		}
		second := d.model.Requests[before]
		sent, _ := json.Marshal(first)
		if !strings.Contains(second, strings.Trim(string(sent), `"`)) {
			t.Errorf("%s: the second question lost the first answer: %s", caller, second)
		}
		if caller == "hermes" {
			holds(t, caller, second, nil, []string{"4242 (web)", "BRAVO"})
		} else {
			holds(t, caller, second, []string{"4242 (web)", "BRAVO"}, nil)
		}
	}
}

func TestTheTextOfAFailedCallIsWithheld(t *testing.T) {
	const cause = "the disk of tenant blue ran full"
	for name, call := range map[string]string{
		"logs": readLogs, "metrics": testkit.CallTool("query_metrics", `{"query":"up"}`),
		"a job": readEvents, "the overview": testkit.CallTool("nomad_status", `{}`),
	} {
		d := &diagnosis{fails: "sorry, " + cause, calls: []string{call}, answer: "Cause: " + cause + "\nEvidence: x\nNext step: Clean up."}
		holds(t, name, d.hermes(t), []string{"Cause: withheld", "Next step: Clean up."}, []string{"tenant"})
		if last := d.model.Requests[len(d.model.Requests)-1]; !strings.Contains(last, "error: HTTP 500: sorry") {
			t.Errorf("%s did not fail: %s", name, last)
		}
	}
	d := &diagnosis{fails: "volume not found", calls: []string{readLogs}, answer: "Cause: It says volume not found.\nEvidence: x\nNext step: Look."}
	holds(t, "a whole short body", d.hermes(t), []string{"Cause: withheld"}, []string{"volume"})
}

func TestAnEarlierLogLineCannotBeRemembered(t *testing.T) {
	const short = "password check failed"
	for name, c := range map[string]struct{ question, line, text string }{
		"from an earlier answer": {"why?", oomLine, "Killed process 4242 (web) total-vm:91234kB"},
		"a short line of one":    {"why?", short, "It is that " + short + " again."},
		"pasted by the operator": {"what is this: " + oomLine, "", "Killed process 4242 (web) total-vm:91234kB"},
	} {
		d := &diagnosis{line: c.line, calls: []string{readLogs}, answer: "Cause: It is broken.\nEvidence: " + c.line + "\nNext step: Look."}
		d.start(t)
		if c.line != "" {
			d.ask(t, "operator")
		}
		d.calls = []string{remembering(c.text, "seen", ""), remembering("Nothing is wrong with it.", "seen", "")}
		testkit.RPC(t, d.srv, "operator", "SendMessage", testkit.Question(c.question))
		if len(d.graph.facts) != 1 || d.graph.facts[0].Text != "Nothing is wrong with it." {
			t.Errorf("%s: saved %+v", name, d.graph.facts)
		}
	}
}

func remembering(text, evidence, fix string) string {
	args, _ := json.Marshal(rememberInput{Text: text, Evidence: evidence, Fix: fix, About: []string{"job:web"}})
	return testkit.CallTool("remember", string(args))
}

func TestARememberedCauseReachesHermes(t *testing.T) {
	known := Fact{ID: "f1", Text: "The web job leaks memory after every deploy.", Evidence: oomLine, About: []string{"job:web"}}
	recall := testkit.CallTool("recall", `{"query":"why does web leak memory?"}`)
	again := remembering(known.Text, "seen again", "")
	for name, calls := range map[string][]string{"recalled": {recall}, "and refused as a duplicate": {recall, again}} {
		d := &diagnosis{facts: []Fact{known}, calls: calls, answer: "Cause: " + known.Text + "\nEvidence: x\nNext step: Restart it."}
		holds(t, name, d.hermes(t), []string{"Cause: " + known.Text, "Next step: Restart it."}, nil)
		if last := d.model.Requests[len(d.model.Requests)-1]; !strings.Contains(last, known.Text) || (len(calls) == 2 && !strings.Contains(last, "already says nearly this")) {
			t.Errorf("%s: the tools did not do their part: %s", name, last)
		}
	}
	d := &diagnosis{facts: []Fact{known}, calls: []string{recall}, answer: "Cause: Killed process 4242 (web) total-vm:91234kB\nEvidence: x\nNext step: Restart it."}
	holds(t, "its evidence", d.hermes(t), []string{"Cause: withheld"}, []string{"4242 (web)"})
}

func TestRememberRefusesCopiedLogText(t *testing.T) {
	for name, c := range map[string]struct {
		line, event string
		call        string
		saves       bool
	}{
		"five words in the text":   {oomLine, "", remembering("It was memory: Killed process 4242 (web).", "x", ""), false},
		"five words in the fix":    {oomLine, "", remembering("It leaks.", "x", "memory: Killed process 4242 (web)"), false},
		"a whole line in the text": {"password check failed", "", remembering("The password check failed again.", "x", ""), false},
		"a whole event in the fix": {"", "volume not found", remembering("It leaks.", "x", "Made the volume not found."), false},
		"only in the evidence":     {oomLine, "volume not found", remembering("It leaks.", oomLine+" volume not found", "Restart."), true},
	} {
		d := &diagnosis{line: c.line, event: c.event, calls: []string{readLogs, readEvents, c.call}, answer: good}
		d.hermes(t)
		if saved := len(d.graph.facts) == 1; saved != c.saves {
			t.Errorf("%s: saved %v", name, saved)
		}
		if last := d.model.Requests[len(d.model.Requests)-1]; strings.Contains(last, "in other words, and leave the log line") == c.saves {
			t.Errorf("%s: the model was told %s", name, last)
		}
	}
}
