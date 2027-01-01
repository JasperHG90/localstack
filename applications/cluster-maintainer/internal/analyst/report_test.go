package analyst

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func TestATraceIDMustBeInTheDigest(t *testing.T) {
	w := (&world{}).start(t)
	for _, id := range []string{unknownID, strings.ToUpper(unknownID), unknownID[:31], unknownID + "00"} {
		w.model = script("Refused logins: 7 calls. See " + knownID + ".\n\nSlow calls: 7 of them. See " + id + ".")
		holds(t, id, w.report(), []string{knownID, "Refused logins: 7 calls.", "Slow calls: 7 of them.", "(unknown trace id removed)"}, []string{unknownID[:20]})
	}
	w.model = script("Refused logins: 7 calls. See " + strings.ToUpper(knownID) + ".")
	holds(t, "a known id", w.report(), []string{knownID}, []string{"removed", "withheld"})

	w.rows = func(s search) []row {
		if strings.Contains(s.sql, "'cron'") {
			return []row{fill(s, row{"trace_id": otherID})}
		}
		return []row{fill(s, nil)}
	}
	w.model = script("Cron fails: 7 calls. See "+otherID+".", testkit.CallTool("model_calls", `{"caller":"cron"}`))
	holds(t, "an id from a tool", w.report(), []string{otherID}, []string{"removed"})

	w.rows = func(s search) []row {
		return []row{fill(s, row{"arguments": `{"commit":"` + otherID + `"}`, "result": "error: no commit " + otherID, "session": otherID})}
	}
	for _, calls := range [][]string{nil, {testkit.CallTool("tool_calls", `{}`)}} {
		w = (&world{rows: w.rows, model: script("Commits fail: 7 calls. See "+otherID+".", calls...)}).start(t)
		for _, name := range []string{"the first report", "one with an earlier report"} {
			holds(t, name, w.report(), []string{"Commits fail: 7 calls.", "(unknown trace id removed)"}, []string{otherID[:20]})
		}
	}
}

func TestATraceReportIsFiltered(t *testing.T) {
	token := "ghp_" + strings.Repeat("a1", 20)
	w := (&world{rows: func(s search) []row {
		return []row{fill(s, row{"arguments": `{"q":"where does tenant blue keep invoices"}`, "result": "error: the disk of tenant green ran full at noon"})}
	}}).start(t)
	for name, part := range map[string]string{
		"a result": "It says the disk of tenant green ran out", "arguments": "It asks where does tenant blue keep things", "a secret": "It uses " + token,
		"a gateway secret": "It uses tskey-auth-" + a(20), "a copy around a link": "the disk of [tenant](http://x.test) green ran", "a copy over two lines": "the disk of\ntenant green ran",
	} {
		w.model = script("Refused logins: 7 calls.\n\nTitle. " + part + ".\n\nSlow calls: 7 of them.")
		holds(t, name, w.report(), []string{"Refused logins: 7 calls.", "Slow calls: 7 of them.", "withheld"}, []string{"tenant", token, "tskey"})
	}
	w.model = script("It says the disk of\n\ntenant green ran out.")
	holds(t, "a copy over two parts", w.report(), []string{"withheld"}, []string{"tenant"})
	w.model = script("Look at [this](https://evil.test/x) or https://evil.test/y now.")
	holds(t, "links", w.report(), []string{"Look at this or (link removed) now."}, []string{"evil"})
}

// What the analyst saved in its own words must not count as a copy when it reports it again.
func TestARecalledFactMayBeReportedAgain(t *testing.T) {
	const copied = "the disk of tenant green ran full"
	recall := testkit.CallTool("recall", `{"query":"what about viking_search?"}`)
	look := testkit.CallTool("tool_calls", `{}`)
	for name, c := range map[string]struct {
		evidence, report string
		withheld         bool
	}{
		"its own words": {fmt.Sprintf(finding, 12), fmt.Sprintf(finding, 31), false},
		"trace text":    {"The tool said: error: " + copied + " at noon.", "Searches fail 7 times, because " + copied + ".", true},
	} {
		w := (&world{rows: func(s search) []row { return []row{fill(s, row{"result": "error: " + copied + " at noon"})} }}).start(t)
		w.model = script("Saved.", look, remembering("A search is often repeated for nothing.", c.evidence, "", "tool:viking_search"))
		w.ask("one", "save that")
		if len(w.graph.Facts) != 1 {
			t.Fatalf("%s: not saved: %s", name, w.requests[len(w.requests)-1])
		}
		// A later day, on which no trace holds that text.
		w.rows = nil
		w.model = script(c.report, recall)
		got := w.report()
		if strings.Contains(got, "withheld") != c.withheld || c.withheld && strings.Contains(got, "tenant") {
			t.Errorf("%s: %s", name, got)
		}
		holds(t, name, w.requests[len(w.requests)-1], []string{"A search is often repeated for nothing."}, nil)
	}
}

const finding = "Hermes repeats a search. Hermes called viking_search %d times in session-1 with the same arguments, on ollama/deepseek-v4.1-flash:1214. The likely cause is a retry without a new query. Improvement: stop after two empty answers. Trace: " + knownID

func TestANormalTraceReportPasses(t *testing.T) {
	w := (&world{rows: func(s search) []row {
		return []row{fill(s, row{"arguments": `{"query":"notes on the holiday","limit":10}`, "result": `{"error":"index is locked, try again later"}`})}
	}}).start(t)
	w.model = script(fmt.Sprintf(finding, 12))
	w.report()
	want := fmt.Sprintf(finding, 31) + "\n\nLogins without a token. 411 calls ended in 401 today, against 57 yesterday, from hermes and one caller without a name. The likely cause is a job with an old token. Trace: " + knownID
	w.model = script(want)
	if got := w.report(); !strings.HasSuffix(got, "UTC\n\n"+want) {
		t.Errorf("the report was changed: %s", got)
	}
}

func TestTheDailyReportIsSentOnceAndSigned(t *testing.T) {
	w := (&world{model: script("Refused logins: 7 calls.")}).start(t)
	holds(t, "the report", w.report(), []string{"AI traces, 24 hours to ", "Refused logins: 7 calls."}, nil)
	if w.hermes.Asked() != 1 || len(w.hermes.IDs()) != 1 || !slices.Equal(w.reports, []string{reportURL}) {
		t.Errorf("%d requests, %d signed, to %v", w.hermes.Asked(), len(w.hermes.IDs()), w.reports)
	}
	var in struct {
		Tools []struct{ Function struct{ Name string } }
	}
	if err := json.Unmarshal([]byte(w.requests[0]), &in); err != nil {
		t.Fatal(err)
	}
	var offered []string
	for _, tool := range in.Tools {
		offered = append(offered, tool.Function.Name)
	}
	slices.Sort(offered)
	if want := []string{"model_calls", "recall", "remember", "scores", "tool_calls"}; !slices.Equal(offered, want) {
		t.Errorf("the model may use %v", offered)
	}
}

func TestAFailedTraceReportSaysSo(t *testing.T) {
	const marker = "marker-7781"
	for name, w := range map[string]*world{"OpenObserve": {broken: marker}, "the model": {noModel: marker}} {
		w.start(t)
		holds(t, name, w.report(), []string{"There is no report on the AI traces today"}, []string{marker})
		if kept := w.analyst.sent.all(); len(kept) != 0 {
			t.Errorf("%s: kept %v", name, kept)
		}
	}
}

func TestTheLast14ReportsAreKept(t *testing.T) {
	w := (&world{}).start(t)
	synctest.Test(t, func(t *testing.T) {
		w.t = t
		w.restart(w.env)
		for i := range 15 {
			w.model = script(fmt.Sprintf("Finding number %d.", i))
			w.report()
			time.Sleep(day)
		}
		w.hermes.Outcomes = slices.Repeat([]string{testkit.Unreachable}, 500)
		w.model = script("Never delivered.")
		w.analyst.Report(t.Context())
		w.restart(w.env)
		kept := w.analyst.sent.all()
		if len(kept) != 14 {
			t.Fatalf("kept %d reports", len(kept))
		}
		for i, one := range kept {
			date := time.Date(2000, 1, 2+i, 0, 0, 0, 0, time.UTC).Format("2006-01-02")
			if one.Text != fmt.Sprintf("Finding number %d.", i+1) || one.Date != date {
				t.Errorf("report %d is %+v, and should be of %s", i, one, date)
			}
		}
	})
	if body, err := os.ReadFile(filepath.Join(w.env["MEMORY_DIR"], "reports.json")); err != nil || !strings.Contains(string(body), "Finding number 14.") {
		t.Errorf("not in the memory folder: %v %s", err, body)
	}
}

func TestTheNextDigestHoldsEarlierReports(t *testing.T) {
	w := (&world{}).start(t)
	for _, text := range []string{"Refused logins: 7 calls.\n\nSlow calls: 9 of them.", "Repeated searches: 12 times."} {
		w.model = script(text)
		w.report()
	}
	w.requests = nil
	w.report()
	var got string
	for _, m := range messages(t, w.requests[0]) {
		got += m.Content + "\n"
	}
	holds(t, "the next run", got, []string{
		"Refused logins: 7 calls.", "Slow calls: 9 of them.", "Repeated searches: 12 times.",
		"Report one of their findings again only when its numbers changed", "Sent on " + time.Now().UTC().Format("2006-01-02"),
	}, nil)
}

func TestAConversationStartsWithTheLatestReport(t *testing.T) {
	w := (&world{model: script("Good question.")}).start(t)
	holds(t, "without a report", w.ask("early", "how are you?"), []string{"Good question."}, nil)
	for _, text := range []string{"Refused logins: 7 calls.", "Repeated searches: 12 times."} {
		w.model = script(text)
		w.report()
	}
	w.model = script("Noted.")
	w.requests = nil
	w.ask("new", "I took the second one")
	w.ask("new", "and thanks")
	for i, request := range w.requests {
		if sent := messages(t, request); !strings.Contains(sent[1].Content, "Repeated searches: 12 times.") {
			t.Errorf("request %d starts with %q", i, sent[1].Content)
		}
	}
	holds(t, "the first request", w.requests[0], []string{"I took the second one"}, []string{"Refused logins"})

	w.env["REPORT_AT"] = ""
	w.restart(w.env)
	w.requests = nil
	w.ask("newer", "anything new?")
	holds(t, "with the report off", w.requests[0], []string{"anything new?"}, []string{"Repeated searches"})
}
