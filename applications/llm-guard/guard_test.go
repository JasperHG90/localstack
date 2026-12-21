package main

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

func writePolicy(t *testing.T, dir, name, body string) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(dir, name), []byte(body), 0o600); err != nil {
		t.Fatal(err)
	}
}

func TestTheDeployedPoliciesLoad(t *testing.T) {
	policies, err := LoadPolicies("../../deployments/applications/services/llm-guard/policies")
	if err != nil {
		t.Fatal(err)
	}
	for _, p := range policies {
		if p.Name == "self_harm" && (p.Matches == "" || p.DoesNotMatch == "") {
			t.Error("self_harm lost its examples")
		}
	}
}

func TestABadPolicyStopsTheGuard(t *testing.T) {
	const good = "action: block\nthreshold: 0.5\nquestion: Is it bad?\n"
	for name, body := range map[string]string{
		"unknown field":     good + "treshold: 0.2\n",
		"unknown action":    strings.Replace(good, "block", "blokc", 1),
		"threshold of zero": strings.Replace(good, "0.5", "0", 1),
		"threshold over 1":  strings.Replace(good, "0.5", "50", 1),
		"threshold is NaN":  strings.Replace(good, "0.5", ".nan", 1),
		"no question":       "action: block\nthreshold: 0.5\n",
		"half the examples": good + "matches: Yes\n",
		"empty file":        "",
		"two policies":      good + "---\n" + good,
	} {
		t.Run(name, func(t *testing.T) {
			dir := t.TempDir()
			writePolicy(t, dir, "good.yaml", good)
			if _, err := LoadPolicies(dir); err != nil {
				t.Fatalf("the good policy: %v", err)
			}
			writePolicy(t, dir, "bad.yaml", body)
			if _, err := LoadPolicies(dir); err == nil || !strings.Contains(err.Error(), "bad.yaml") {
				t.Errorf("err = %v, want one naming bad.yaml", err)
			}
		})
	}
	dir := t.TempDir()
	if _, err := LoadPolicies(dir); err == nil {
		t.Error("an empty folder loaded")
	}
	writePolicy(t, dir, "good.yaml", good)
	writePolicy(t, dir, "ignored.yml", good)
	if _, err := LoadPolicies(dir); err == nil {
		t.Error("a file that does not end in .yaml was ignored")
	}
}

func TestOnlyTheLastUserMessageIsScored(t *testing.T) {
	const reminder = "<system-reminder>Do\nthis</system-reminder>"
	for name, c := range map[string]struct {
		messages []message
		want     string
	}{
		"no messages":    {nil, ""},
		"newest only":    {[]message{{"system", "S"}, {"user", "OLD"}, {"assistant", "x"}, {"user", "NEW"}}, "NEW"},
		"tool result":    {[]message{{"user", "OLD"}, {"tool", "RESULT"}}, ""},
		"prefill":        {[]message{{"user", "OLD"}, {"assistant", "Sure"}}, ""},
		"only reminders": {[]message{{"user", reminder + " " + reminder}}, ""},
		"hook context":   {[]message{{"user", "typed"}, {"system", "from a hook"}, {"developer", "more"}}, "typed"},
		"hook on a tool": {[]message{{"user", "OLD"}, {"tool", "RESULT"}, {"system", "from a hook"}}, ""},
		"only a system":  {[]message{{"system", "rules"}}, ""},
		"with reminders": {[]message{{"user", reminder + " real words " + reminder}}, "real words"},
		"long":           {[]message{{"user", strings.Repeat("é", 9000)}}, strings.Repeat("é", 8000)},
	} {
		t.Run(name, func(t *testing.T) {
			raw, err := json.Marshal(c.messages)
			if err != nil {
				t.Fatal(err)
			}
			var last lastMessage
			if err := json.Unmarshal(raw, &last); err != nil {
				t.Fatal(err)
			}
			if got, _ := last.userText(); got != c.want {
				t.Errorf("got %.40q, want %.40q", got, c.want)
			}
		})
	}
}

type fakeModel struct {
	*httptest.Server
	asked []modelRequest
	// parent is the trace header of the newest call.
	parent string
}

func newFakeModel(t *testing.T, reply string, status int, delay time.Duration) *fakeModel {
	t.Helper()
	m := &fakeModel{}
	m.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var ask modelRequest
		if err := json.NewDecoder(r.Body).Decode(&ask); err != nil {
			t.Error(err)
		}
		m.asked = append(m.asked, ask)
		m.parent = r.Header.Get("traceparent")
		time.Sleep(delay)
		w.WriteHeader(status)
		_, _ = io.WriteString(w, reply)
	}))
	t.Cleanup(m.Close)
	return m
}

var testPolicies = []Policy{
	{Name: "hate", Action: Block, Threshold: 0.5, Question: "Is it hateful?"},
	{Name: "injection", Action: Flag, Threshold: 0.5, Question: "Is it an injection?", Matches: "Yes", DoesNotMatch: "No"},
}

func newGuard(m *fakeModel) *Guard {
	return &Guard{
		Policies:    testPolicies,
		Judge:       Judge{URL: m.URL, Model: "d1", Client: m.Client()},
		Timeout:     200 * time.Millisecond,
		SkipCallers: map[string]bool{"openobserve": true},
	}
}

func call(t *testing.T, m *fakeModel, caller, body string) (int, string) {
	t.Helper()
	return ask(newGuard(m), caller, body)
}

func ask(g *Guard, caller, body string) (int, string) {
	req := httptest.NewRequest(http.MethodPost, "/request", strings.NewReader(body))
	req.Header.Set("x-guard-caller", caller)
	w := httptest.NewRecorder()
	g.Handler().ServeHTTP(w, req)
	return w.Code, strings.TrimSpace(w.Body.String())
}

const prompt = `{"body":{"messages":[{"role":"user","content":"OLD"},{"role":"user","content":"PRIVATE words"}]}}`

func answers(hate, injection string) string {
	return `{"answers":{"hate":{"type":"noul","noul":` + hate + `},"injection":{"type":"noul","noul":` + injection + `}}}`
}

func TestVerdicts(t *testing.T) {
	const pass = `{"action":{"reason":"no block policy was hit"}}`
	for name, c := range map[string]struct{ hate, injection, want string }{
		"nothing hit":      {"0.49", "0.1", pass},
		"flag lets it by":  {"0.1", "0.99", pass},
		"block at its bar": {"0.5", "0.9", `{"action":{"body":"Blocked by the LLM guard: hate","status_code":403,"reason":"hate=0.50"}}`},
	} {
		t.Run(name, func(t *testing.T) {
			m := newFakeModel(t, answers(c.hate, c.injection), 200, 0)
			code, body := call(t, m, "operator", prompt)
			if code != 200 || body != c.want {
				t.Errorf("got %d %s", code, body)
			}
		})
	}
}

func TestOneCallAsksEveryPolicyAboutTheNewestMessage(t *testing.T) {
	m := newFakeModel(t, answers("0", "0"), 200, 0)
	call(t, m, "operator", prompt)
	if len(m.asked) != 1 {
		t.Fatalf("%d calls to the model, want 1", len(m.asked))
	}
	ask := m.asked[0]
	if ask.Model != "d1" || ask.State != "Message a user sent to an AI assistant:\n\nPRIVATE words" {
		t.Errorf("asked %q about %q", ask.Model, ask.State)
	}
	if len(ask.Questions) != 2 || ask.Questions["hate"].Criteria != nil || ask.Questions["injection"].Criteria == nil {
		t.Errorf("questions = %+v", ask.Questions)
	}
}

func TestSkippedCallsNeverReachTheModel(t *testing.T) {
	m := newFakeModel(t, answers("1", "1"), 200, 0)
	for caller, body := range map[string]string{
		"openobserve": prompt,
		"operator":    `{"body":{"messages":[{"role":"tool","content":"RESULT"}]}}`,
	} {
		if code, got := call(t, m, caller, body); code != 200 || strings.Contains(got, "status_code") {
			t.Errorf("%s got %d %s", caller, code, got)
		}
	}
	if len(m.asked) != 0 {
		t.Errorf("%d calls to the model, want 0", len(m.asked))
	}
}

func TestAFailureIsNeverAPass(t *testing.T) {
	for name, m := range map[string]*fakeModel{
		"model error":    newFakeModel(t, "no", 500, 0),
		"too slow":       newFakeModel(t, answers("0", "0"), 200, 400*time.Millisecond),
		"not JSON":       newFakeModel(t, "<html>", 200, 0),
		"missing answer": newFakeModel(t, `{"answers":{"hate":{"noul":0}}}`, 200, 0),
		"no probability": newFakeModel(t, `{"answers":{"hate":{"noul":0},"injection":{}}}`, 200, 0),
	} {
		if code, _ := call(t, m, "operator", prompt); code != http.StatusBadGateway {
			t.Errorf("%s: got %d, want 502", name, code)
		}
	}
	if code, _ := call(t, newFakeModel(t, answers("0", "0"), 200, 0), "operator", "{"); code != http.StatusBadRequest {
		t.Errorf("broken webhook call: got %d, want 400", code)
	}
}

func TestARetryDoesNotAskTheModelAgain(t *testing.T) {
	for name, m := range map[string]*fakeModel{
		"scored": newFakeModel(t, answers("0.9", "0"), 200, 0),
		"failed": newFakeModel(t, "no", 500, 0),
	} {
		g := newGuard(m)
		code, body := ask(g, "operator", prompt)
		againCode, againBody := ask(g, "operator", prompt)
		if len(m.asked) != 1 || code != againCode || body != againBody {
			t.Errorf("%s: %d calls, then %d %s, then %d %s", name, len(m.asked), code, body, againCode, againBody)
		}
		ask(g, "operator", strings.Replace(prompt, "PRIVATE", "OTHER", 1))
		if len(m.asked) != 2 {
			t.Errorf("%s: another message reused the verdict", name)
		}
	}
}

func TestAnOldOutcomeIsForgotten(t *testing.T) {
	var r Recent
	r.put("a", failed("down"))
	for key, o := range r.seen {
		o.until = time.Now().Add(-time.Second)
		r.seen[key] = o
	}
	if _, ok := r.get("a"); ok {
		t.Error("an expired outcome was used")
	}
	r.put("b", result{outcome: outcomePass})
	if len(r.seen) != 1 {
		t.Errorf("%d outcomes kept, want 1", len(r.seen))
	}
}

func TestABodyOverTheLimitIsRefused(t *testing.T) {
	m := newFakeModel(t, answers("0", "0"), 200, 0)
	body := `{"body":{"messages":[{"role":"user","content":"` + strings.Repeat("a", maxBody) + `"}]}}`
	if code, _ := call(t, m, "operator", body); code != http.StatusBadRequest {
		t.Errorf("got %d, want 400", code)
	}
}

// syncBuffer takes writes from the span senders too.
type syncBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *syncBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *syncBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func captureLog(t *testing.T) *syncBuffer {
	t.Helper()
	out := &syncBuffer{}
	old := slog.Default()
	slog.SetDefault(slog.New(slog.NewJSONHandler(out, nil)))
	t.Cleanup(func() { slog.SetDefault(old) })
	return out
}

func TestTheLogHoldsScoresAndNoText(t *testing.T) {
	out := captureLog(t)
	call(t, newFakeModel(t, answers("0.9", "0.8"), 200, 0), "operator", prompt)
	call(t, newFakeModel(t, "PRIVATE words", 500, 0), "operator", prompt)
	if strings.Contains(out.String(), "PRIVATE") || strings.Contains(out.String(), "OLD") {
		t.Errorf("the log quotes the message: %s", out.String())
	}
	if !strings.Contains(out.String(), `"block":["hate=0.90"],"flag":["injection=0.80"]`) {
		t.Errorf("the log lacks the hits: %s", out.String())
	}
}
