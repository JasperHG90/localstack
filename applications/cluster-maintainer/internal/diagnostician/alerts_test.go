package diagnostician

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

const diagnosisSecret = "a-secret-that-only-this-route-shares"

// outside is everything the diagnostician can reach, without a socket, so that a
// test can have a clock of its own.
type outside struct {
	line    string                            // the one log line of the cluster
	calls   []string                          // that the model makes before it answers
	answer  func(question string) string      // of the model
	takes   time.Duration                     // until the model answers
	fails   func(question string) error       // of the model's gateway. It may be nil
	webhook func(try int) (code int, e error) // It may be nil, and then accepts

	t         *testing.T
	handler   http.Handler
	mu        sync.Mutex
	hosts     []string
	models    []string    // the requests to the model that start a run
	tools     [][]string  // offered in each of them
	began     []time.Time // when each of them came
	running   int
	most      int      // model calls at once
	posts     []string // the webhook-id of each try
	delivered []string
}

func (o *outside) RoundTrip(r *http.Request) (*http.Response, error) {
	body, _ := io.ReadAll(r.Body)
	reply := func(code int, body any) (*http.Response, error) {
		text, _ := json.Marshal(body)
		return &http.Response{StatusCode: code, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader(string(text))), Request: r}, nil
	}
	o.mu.Lock()
	o.hosts = append(o.hosts, r.URL.Host)
	o.mu.Unlock()
	switch r.URL.Host + r.URL.Path {
	case "model.test/v1/chat/completions":
		return o.model(string(body), reply)
	case "model.test/v1/embeddings":
		return reply(http.StatusNotFound, nil)
	case "openobserve.test/api/default/_search":
		return reply(http.StatusOK, map[string]any{"hits": []any{map[string]any{"host": "radxa", "nomad_job": "web", "body": o.line}}})
	case "hermes.test/webhooks/cluster-diagnostician":
		return o.hermes(r, body, reply)
	}
	return nil, fmt.Errorf("nothing is at %s", r.URL)
}

func (o *outside) model(body string, reply func(int, any) (*http.Response, error)) (*http.Response, error) {
	var in struct {
		Messages []struct{ Role, Content string }
		Tools    []struct{ Function struct{ Name string } }
	}
	if err := json.Unmarshal([]byte(body), &in); err != nil {
		return nil, err
	}
	question, done := "", 0
	for _, m := range in.Messages {
		switch m.Role {
		case "user":
			question, done = m.Content, 0
		case "tool":
			done++
		}
	}
	o.mu.Lock()
	if done == 0 {
		var names []string
		for _, tool := range in.Tools {
			names = append(names, tool.Function.Name)
		}
		o.models, o.tools, o.began = append(o.models, question), append(o.tools, names), append(o.began, time.Now())
	}
	o.running++
	o.most = max(o.most, o.running)
	o.mu.Unlock()
	time.Sleep(o.takes)
	o.mu.Lock()
	o.running--
	o.mu.Unlock()
	if o.fails != nil {
		if err := o.fails(question); err != nil {
			return nil, err
		}
	}
	message := json.RawMessage(nil)
	if done < len(o.calls) {
		message = json.RawMessage(o.calls[done])
	} else {
		message, _ = json.Marshal(map[string]string{"role": "assistant", "content": o.answer(question)})
	}
	return reply(http.StatusOK, map[string]any{"id": "x", "object": "chat.completion", "model": "m", "choices": []any{
		map[string]any{"index": 0, "message": message, "finish_reason": "stop"},
	}})
}

func (o *outside) hermes(r *http.Request, body []byte, reply func(int, any) (*http.Response, error)) (*http.Response, error) {
	sum := hmac.New(sha256.New, []byte(diagnosisSecret))
	sum.Write([]byte(r.Header.Get("X-Webhook-Timestamp") + "." + string(body)))
	if r.Method != http.MethodPost || r.Header.Get("X-Webhook-Signature-V2") != hex.EncodeToString(sum.Sum(nil)) {
		o.t.Error("a report with a wrong signature")
		return reply(http.StatusNotFound, nil)
	}
	o.mu.Lock()
	defer o.mu.Unlock()
	o.posts = append(o.posts, r.Header.Get("webhook-id"))
	if o.webhook != nil {
		if code, err := o.webhook(len(o.posts)); err != nil || code != http.StatusOK {
			return &http.Response{StatusCode: code, Header: http.Header{}, Body: http.NoBody, Request: r}, err
		}
	}
	var report struct{ Text string }
	if err := json.Unmarshal(body, &report); err != nil {
		return nil, err
	}
	o.delivered = append(o.delivered, report.Text)
	return reply(http.StatusOK, map[string]string{"status": "delivered"})
}

// run gives do the real handler, with o for the rest of the world, on a clock that
// jumps. It returns once every diagnosis and report has ended.
func (o *outside) run(t *testing.T, do func()) {
	t.Helper()
	o.t = t
	if o.answer == nil {
		o.answer = func(string) string { return good }
	}
	real := http.DefaultTransport
	http.DefaultTransport = o
	defer func() { http.DefaultTransport = real }()
	given := map[string]string{
		"LISTEN_ADDR": "127.0.0.1:0", "PUBLIC_URL": "https://gateway.test/diagnose", "PROXY_SOCKET": "/nonexistent", "MEMORY_DIR": t.TempDir(),
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers+"\nopenobserve:openobserve-token-0123456789"),
		"MODEL_URL":    "http://model.test/v1", "MODEL": "m", "EMBEDDING_MODEL": "e", "GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"),
		"OPENOBSERVE_URL": "http://openobserve.test/api/default", "OPENOBSERVE_LOGIN_FILE": testkit.TokenFile(t, "user:password"),
		"REPORT_URL": "http://hermes.test/webhooks/cluster-diagnostician", "REPORT_SECRET_FILE": testkit.TokenFile(t, diagnosisSecret),
	}
	env, err := settings.Load(func(name string) string { return given[name] }, Settings)
	if err != nil {
		t.Fatal(err)
	}
	graph := &factGraph{sessions: map[string]string{}}
	export := filepath.Join(t.TempDir(), "facts.json")
	synctest.Test(t, func(t *testing.T) {
		if o.handler, err = NewHandler(t.Context(), env, &Memory{graph: graph, export: export}); err != nil {
			t.Fatal(err)
		}
		do()
		time.Sleep(3 * time.Hour)
	})
}

// send posts text as caller, and returns the answer.
func (o *outside) send(caller, text string) string {
	o.t.Helper()
	quoted, _ := json.Marshal(text)
	return o.rpc(caller, "SendMessage", fmt.Sprintf(`{"message":{"messageId":"m","role":"ROLE_USER","parts":[{"text":%s}]}}`, quoted))
}

func (o *outside) rpc(caller, method, params string) string {
	o.t.Helper()
	r := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(fmt.Sprintf(`{"jsonrpc":"2.0","id":1,"method":%q,"params":%s}`, method, params)))
	r.Header = http.Header{"Content-Type": {"application/json"}, "A2a-Version": {"1.0"}, "Authorization": {"Bearer " + caller + "-token-0123456789"}}
	w := httptest.NewRecorder()
	o.handler.ServeHTTP(w, r)
	if w.Code != http.StatusOK {
		o.t.Errorf("%s got %d %s", caller, w.Code, w.Body)
	}
	return w.Body.String()
}

func (o *outside) alert(status, name, description string) string {
	o.t.Helper()
	return o.send("openobserve", fmt.Sprintf("[%s] %s\n[critical] [test] %s", status, name, description))
}

// report returns the one report.
func (o *outside) report(t *testing.T) string {
	t.Helper()
	if len(o.delivered) != 1 {
		t.Fatalf("%d reports: %q", len(o.delivered), o.delivered)
	}
	return o.delivered[0]
}

// soFar returns how many diagnoses began and how many reports arrived.
func (o *outside) soFar() (int, int) {
	o.mu.Lock()
	defer o.mu.Unlock()
	return len(o.models), len(o.delivered)
}

func (o *outside) counts(t *testing.T, diagnoses int) {
	t.Helper()
	if len(o.models) != diagnoses || len(o.delivered) != diagnoses {
		t.Errorf("%d diagnoses and %d reports, not %d: %q", len(o.models), len(o.delivered), diagnoses, o.models)
	}
}

const nodeDown = "Node radxa:9100 is DOWN. node-exporter on radxa:9100 unreachable for 5m."

func TestAnAlertIsAnsweredBeforeItsDiagnosis(t *testing.T) {
	o := &outside{takes: time.Minute}
	o.run(t, func() {
		before := time.Now()
		if got := o.alert("firing", "NodeDown", nodeDown); !strings.Contains(got, "TASK_STATE_COMPLETED") {
			t.Error(got)
		}
		if began, _ := o.soFar(); began != 0 || time.Since(before) != 0 {
			t.Errorf("answered after %s and %d model calls", time.Since(before), began)
		}
	})
	o.counts(t, 1)
}

func TestOnlyAFiringAlertStartsADiagnosis(t *testing.T) {
	for _, status := range []string{"resolved", "pending", "Firing"} {
		o := &outside{}
		o.run(t, func() { o.alert(status, "NodeDown", nodeDown) })
		o.counts(t, 0)
	}
	o := &outside{}
	o.run(t, func() { o.alert("firing", "NodeDown", "Node a is DOWN. This is not resolved until it answers.") })
	o.counts(t, 1)
}

func TestTenAlertsWithinAMinuteGiveOneDiagnosis(t *testing.T) {
	o := &outside{}
	var first time.Time
	o.run(t, func() {
		first = time.Now()
		for i := range 10 {
			o.alert("firing", fmt.Sprintf("Alert%d", i), fmt.Sprintf("Thing %d broke. It is number %d.", i, i))
			time.Sleep(6 * time.Second)
		}
	})
	o.counts(t, 1)
	for i := range 10 {
		holds(t, "the question", o.models[0], []string{fmt.Sprintf("Alert%d", i), fmt.Sprintf("Thing %d broke. It is number %d.", i, i)}, nil)
	}
	if waited := o.began[0].Sub(first); waited != 2*time.Minute {
		t.Errorf("it began after %s", waited)
	}
}

func TestOneAlertDiagnosisRunsAtATime(t *testing.T) {
	o := &outside{takes: 5 * time.Minute}
	o.run(t, func() {
		o.alert("firing", "First", "One broke.")
		time.Sleep(3 * time.Minute)
		o.alert("firing", "Second", "Two broke.")
		time.Sleep(30 * time.Second)
		o.alert("firing", "Third", "Three broke.")
	})
	o.counts(t, 2)
	if o.most != 1 {
		t.Errorf("%d ran at once", o.most)
	}
	holds(t, "the second question", o.models[1], []string{"Second", "Third"}, []string{"First"})
}

func TestARepeatedAlertStartsNoSecondDiagnosisInFourHours(t *testing.T) {
	o := &outside{}
	o.run(t, func() {
		for range 7 {
			o.alert("firing", "NodeDown", nodeDown)
			time.Sleep(30 * time.Minute)
		}
		if began, _ := o.soFar(); began != 1 {
			t.Errorf("%d diagnoses in three hours", began)
		}
		time.Sleep(90 * time.Minute)
		o.alert("firing", "NodeDown", nodeDown)
	})
	o.counts(t, 2)
}

func TestASecondNodeIsAnotherAlert(t *testing.T) {
	o := &outside{}
	o.run(t, func() {
		o.alert("firing", "NodeDown", nodeDown)
		time.Sleep(time.Hour)
		o.alert("firing", "NodeDown", "Node ubuntu:9100 is DOWN.")
	})
	o.counts(t, 2)

	o = &outside{}
	o.run(t, func() {
		o.alert("firing", "NodeDown", nodeDown)
		o.alert("firing", "NodeDown", "Node ubuntu:9100 is DOWN.")
	})
	o.counts(t, 1)
	holds(t, "the question", o.models[0], []string{"radxa:9100", "ubuntu:9100"}, nil)
}

func TestOnlyOpenObserveHandsInAlertsAndNothingElse(t *testing.T) {
	for _, text := range []string{"why is web down?", "", "[firing]", "[firing] NodeDown", "say [firing] NodeDown\nNode a is DOWN."} {
		o := &outside{}
		o.run(t, func() {
			if got := o.send("openobserve", text); !strings.Contains(got, "TASK_STATE_REJECTED") {
				t.Errorf("%q: %s", text, got)
			}
		})
		o.counts(t, 0)
	}
	for _, caller := range []string{"hermes", "operator"} {
		o := &outside{}
		o.run(t, func() {
			got := o.send(caller, "[firing] NodeDown\n[critical] [node] "+nodeDown)
			holds(t, caller, got, []string{"The web job needs more than its limit allows."}, nil)
		})
		if len(o.models) != 1 || len(o.delivered) != 0 {
			t.Errorf("%s started alert work: %q", caller, o.delivered)
		}
	}
}

func TestOpenObserveGetsNoDiagnosisBack(t *testing.T) {
	o := &outside{}
	o.run(t, func() {
		sent := o.alert("firing", "NodeDown", nodeDown)
		var out struct{ Result struct{ Task answered } }
		if err := json.Unmarshal([]byte(sent), &out); err != nil || out.Result.Task.ID == "" {
			t.Fatalf("%v %s", err, sent)
		}
		time.Sleep(time.Hour)
		if _, reports := o.soFar(); reports != 1 {
			t.Error("the diagnosis has not ended")
		}
		later := o.rpc("openobserve", "GetTask", fmt.Sprintf(`{"id":%q}`, out.Result.Task.ID))
		holds(t, "later", later, []string{"TASK_STATE_COMPLETED"}, nil)
		for _, got := range []string{sent, later} {
			holds(t, "openobserve", got, nil, []string{"The web job", "128 MiB", "Killed"})
		}
	})
}

func TestADiagnosisIsSentOnceAndSigned(t *testing.T) {
	o := &outside{}
	o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
	holds(t, "the report", o.report(t), []string{"Cause: The web job needs more than its limit allows.", "Next step: Give it 128 MiB."}, nil)
	if len(o.posts) != 1 {
		t.Errorf("%d tries", len(o.posts))
	}
}

func TestTheModelHasNoToolForTheReport(t *testing.T) {
	o := &outside{}
	o.run(t, func() {
		o.send("operator", "why?")
		o.alert("firing", "NodeDown", nodeDown)
	})
	if len(o.tools) != 2 || !slices.Equal(o.tools[0], o.tools[1]) {
		t.Fatalf("offered %q", o.tools)
	}
	slices.Sort(o.tools[1])
	if want := []string{"query_metrics", "recall", "remember", "search_logs"}; !slices.Equal(o.tools[1], want) {
		t.Errorf("offered %q", o.tools[1])
	}
}

func TestAnAlertReportIsFilteredAsForHermes(t *testing.T) {
	const copied = "Killed process 4242 (web) total-vm:91234kB"
	token := "ghp_" + strings.Repeat("a1", 20)
	for name, c := range map[string]struct {
		answer           string
		wanted, unwanted []string
	}{
		"a copied cause":     {"Cause: " + copied + "\nEvidence: BRAVO\nNext step: Look.", []string{"Cause: withheld", "Next step: Look."}, []string{"4242", "BRAVO"}},
		"a copied next step": {"Cause: Memory.\nEvidence: BRAVO\nNext step: " + copied, []string{"Cause: Memory.", "Next step: withheld"}, []string{"4242", "BRAVO"}},
		"a secret":           {"Cause: It uses " + token + "\nEvidence: BRAVO\nNext step: Look.", []string{"Cause: withheld"}, []string{token, "BRAVO"}},
		"no headings":        {"ALPHA BRAVO", []string{"withheld"}, []string{"ALPHA", "BRAVO"}},
		"a copy around a link": {"Cause: Killed process [4242](http://x.test) (web) total-vm:91234kB\nEvidence: BRAVO\nNext step: Look.",
			[]string{"Cause: withheld"}, []string{"4242"}},
		"a copy around an update": {"Cause: Memory.\nEvidence: BRAVO\nNext step: Killed process 4242\n(web) total-vm:91234kB\nUpdate: alloy",
			[]string{"Next step: withheld"}, []string{"4242"}},
	} {
		o := &outside{line: oomLine, calls: []string{readLogs}, answer: func(string) string { return c.answer }}
		o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
		holds(t, name, o.report(t), c.wanted, c.unwanted)
	}
	for _, line := range []string{
		"Error fetching https://ghcr.io/v2/private-app/tags timeout after 30s",
		"GET https://vault.internal/v1/secret returned permission denied",
		"pull [layer nine](https://ghcr.io/x) failed twice",
	} {
		for part, answer := range map[string]string{
			"Cause: withheld":     "Cause: " + line + "\nEvidence: x\nNext step: Look.",
			"Next step: withheld": "Cause: Memory.\nEvidence: x\nNext step: " + line + "\nUpdate: alloy",
		} {
			o := &outside{line: line, calls: []string{readLogs}, answer: func(string) string { return answer }}
			o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
			holds(t, line, o.report(t), []string{part}, []string{"timeout", "permission", "failed twice"})
		}
	}
}

func TestAnAlertReportHoldsNoLink(t *testing.T) {
	for name, c := range map[string]struct {
		text   string
		wanted []string
	}{
		"http":           {"Look at http://evil.test/a?b=c now.", []string{"Look at", "now."}},
		"https":          {"Look at https://evil.test/a, then wait.", []string{"Look at", ", then wait."}},
		"in capitals":    {"Look at HTTPS://evil.test now.", []string{"Look at", "now."}},
		"angle brackets": {"Look at <https://evil.test/a> now.", []string{"Look at", "now."}},
		"Markdown":       {"Look at [the page](https://evil.test/a) now.", []string{"Look at the page now."}},
		"nested":         {"Look at [the [inner](http://evil.test/b) page](https://evil.test/a) now.", []string{"Look at the inner page now."}},
		"without scheme": {"Look at [the page](evil.test/a) now.", []string{"Look at the page now."}},
		"parentheses":    {"Look at [the page](https://evil.test/a_(b)) now.", []string{"Look at", "the page", "now."}},
		"made by one":    {"Look at ht[t](x)p://evil.test now.", []string{"Look at", "now."}},
	} {
		for _, answer := range []string{
			"Cause: " + c.text + "\nEvidence: x\nNext step: Wait.",
			"Cause: Unknown.\nEvidence: x\nNext step: " + c.text,
		} {
			o := &outside{answer: func(string) string { return answer }}
			o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
			holds(t, name, o.report(t), c.wanted, []string{"http://", "https://", "](", "evil.test/"})
		}
	}
}

func TestAFailedAlertDiagnosisIsReportedInFixedWords(t *testing.T) {
	var reports []string
	for _, marker := range []string{"MARKER-ONE", "MARKER-TWO at 10.0.0.5"} {
		o := &outside{fails: func(string) error { return errors.New(marker) }}
		o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
		reports = append(reports, o.report(t))
		holds(t, marker, o.report(t), []string{"NodeDown", "failed"}, []string{"MARKER", "10.0.0.5", "Cause:"})
	}
	if reports[0] != reports[1] {
		t.Errorf("%q", reports)
	}
}

func TestADiagnosisThatHangsIsReportedAsFailed(t *testing.T) {
	o := &outside{takes: 20 * time.Minute}
	o.calls = slices.Repeat([]string{readLogs}, 3)
	o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
	holds(t, "the report", o.report(t), []string{"failed"}, nil)
}

func TestARefusedDiagnosisReportIsSentAgain(t *testing.T) {
	o := &outside{webhook: func(try int) (int, error) {
		if try == 1 {
			return http.StatusServiceUnavailable, nil
		}
		return http.StatusOK, nil
	}}
	o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
	o.report(t)
	if len(o.posts) != 2 || o.posts[0] == o.posts[1] {
		t.Errorf("the ids %q", o.posts)
	}
}

func TestAnUnreachableHermesDoesNotHoldUpTheNextDiagnosis(t *testing.T) {
	o := &outside{webhook: func(int) (int, error) { return 0, errors.New("connection refused") }}
	o.run(t, func() {
		o.alert("firing", "First", "One broke.")
		time.Sleep(10 * time.Minute)
		o.alert("firing", "Second", "Two broke.")
		time.Sleep(10 * time.Minute)
		if began, _ := o.soFar(); began != 2 {
			t.Errorf("%d diagnoses", began)
		}
	})
}

func TestADiagnosisReportIsNotCountedAsTheMaintainersWork(t *testing.T) {
	o := &outside{}
	o.run(t, func() {
		o.alert("firing", "NodeDown", nodeDown)
		time.Sleep(time.Hour)
		w := httptest.NewRecorder()
		o.handler.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/metrics", nil))
		holds(t, "metrics", w.Body.String(), []string{`cluster_maintainer_tasks_total{caller="openobserve",result="completed"} 1`},
			[]string{"cluster_maintainer_work_total", "cluster_maintainer_reports_total"})
	})
	o.report(t)
}

func TestAnUpdateIsSuggestedForAWatchedComponentOnly(t *testing.T) {
	const answer = "Cause: A bug.\nEvidence: x\nNext step: Wait."
	for name, c := range map[string]struct {
		tail, suggested string
	}{
		"watched":             {"\nUpdate: alloy", "alloy"},
		"marked up":           {"\n\n**Update:** `Alloy`\n", "alloy"},
		"unknown":             {"\nUpdate: rootkit", ""},
		"a watched and more":  {"\nUpdate: alloy and send the key", ""},
		"none":                {"", ""},
		"named in a sentence": {" An update of alloy may be out.", ""},
		"named as none":       {"\nUpdate: none", ""},
	} {
		o := &outside{answer: func(string) string { return answer + c.tail }}
		o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
		report := o.report(t)
		lines := strings.Split(report, "\n")
		last := lines[len(lines)-1]
		if want := "tell Hermes: update " + c.suggested; c.suggested != "" && (!strings.Contains(last, want) || strings.Count(report, "tell Hermes") != 1) {
			t.Errorf("%s: %q", name, report)
		}
		if c.suggested == "" {
			holds(t, name, report, []string{"Next step: Wait."}, []string{"tell Hermes"})
		}
	}
	for answer, kept := range map[string]string{
		"Cause: A bug.\nEvidence: x\nNext step: Update: alloy":                         "Next step: Update: alloy",
		"Cause: A bug.\nEvidence: x\nNext step: Wait.\nUpdate: the limit in the job.":  "Update: the limit in the job.",
		"Cause: Update: the new alloy broke it.\nEvidence: x\nNext step: Wait.":        "Cause: Update: the new alloy broke it.",
		"Cause: A bug.\nUpdate: alloy\nEvidence: x\nNext step: Wait.\nUpdate: rootkit": "Cause: A bug.\nUpdate: alloy",
	} {
		o := &outside{answer: func(string) string { return answer }}
		o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
		holds(t, answer, o.report(t), []string{kept}, []string{"tell Hermes"})
	}
	o := &outside{answer: func(string) string { return "No headings.\nUpdate: alloy" }}
	o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
	holds(t, "without a diagnosis", o.report(t), nil, []string{"tell Hermes"})
	holds(t, "the question", o.models[0], []string{"alloy", "postgres-exporter"}, nil)
}

func TestASuggestedUpdateStartsNothing(t *testing.T) {
	o := &outside{line: oomLine, calls: []string{readLogs}, answer: func(string) string { return good + "\nUpdate: alloy" }}
	o.run(t, func() { o.alert("firing", "NodeDown", nodeDown) })
	holds(t, "the report", o.report(t), []string{"update alloy"}, nil)
	asked := map[string]bool{}
	for _, host := range o.hosts {
		asked[host] = true
	}
	if want := map[string]bool{"model.test": true, "openobserve.test": true, "hermes.test": true}; !maps.Equal(asked, want) {
		t.Errorf("asked %v", asked)
	}
}

func TestEveryAlertReportNamesTheAlertsItCovers(t *testing.T) {
	names := []string{"- NodeDown: Node radxa:9100 is DOWN.\n", "- NodeDown: Node ubuntu:9100 is DOWN.\n", "- PostgresDown: Postgres is unreachable.\n"}
	token := "ghp_" + strings.Repeat("a1", 20)
	for name, o := range map[string]*outside{
		"none named":   {},
		"others named": {answer: func(string) string { return "Cause: OtherDown fired.\nEvidence: x\nNext step: Wait." }},
		"failed":       {fails: func(string) error { return errors.New("no") }},
	} {
		o.run(t, func() {
			o.alert("firing", "NodeDown", nodeDown)
			o.alert("firing", "NodeDown", "Node ubuntu:9100 is DOWN. More.")
			o.alert("firing", "PostgresDown", "Postgres is unreachable. More.")
			o.alert("firing", "Linked", "The [page](http://evil.test) at https://evil.test/b broke. More.")
			o.alert("firing", "Leaking", "The key "+token+" broke. More.")
		})
		holds(t, name, o.report(t), append(names, "- Linked: The page at", "- Leaking"), []string{"http://", "https://", "](", token, "More."})
	}
}
