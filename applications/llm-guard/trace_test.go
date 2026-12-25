package main

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

const (
	traceID  = "0af7651916cd43dd8448eb211c80319c"
	callSpan = "b7ad6b7169203331"
)

// sentSpan checks one prompt and returns the span the collector got.
func sentSpan(t *testing.T, m *fakeModel, caller, body, parent string) (map[string]any, string) {
	t.Helper()
	got := make(chan string, 1)
	collector := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		raw, _ := io.ReadAll(r.Body)
		got <- string(raw)
	}))
	defer collector.Close()
	g := newGuard(m)
	g.Tracer = NewTracer(collector.URL)
	req := httptest.NewRequest(http.MethodPost, "/request", strings.NewReader(body))
	req.Header.Set("x-guard-caller", caller)
	req.Header.Set(traceHeader, parent)
	g.Handler().ServeHTTP(httptest.NewRecorder(), req)
	select {
	case raw := <-got:
		var sent struct {
			ResourceSpans []struct {
				ScopeSpans []struct{ Spans []map[string]any }
			}
		}
		if err := json.Unmarshal([]byte(raw), &sent); err != nil {
			t.Fatal(err)
		}
		return sent.ResourceSpans[0].ScopeSpans[0].Spans[0], raw
	case <-time.After(300 * time.Millisecond):
		return nil, ""
	}
}

func TestTheSpanSaysWhatHappenedToTheCall(t *testing.T) {
	const parent = "00-" + traceID + "-" + callSpan + "-01"
	toolResult := `{"body":{"messages":[{"role":"tool","content":"PRIVATE"}]}}`
	for name, c := range map[string]struct {
		hate, injection string
		status          int
		body            string
		want            []string
	}{
		"block":  {"0.9", "0.8", 200, prompt, []string{`"block"`, "hate=0.90 (block), injection=0.80 (flag)", `"hate=0.90, injection=0.80"`}},
		"flag":   {"0", "0.8", 200, prompt, []string{`"flag"`, "injection=0.80 (flag)"}},
		"pass":   {"0", "0", 200, prompt, []string{`"pass"`, `"hate=0.00, injection=0.00"`, `"guard.prompt_masked","value":{"stringValue":"false"}`}},
		"failed": {"0", "0", 500, prompt, []string{`"failed"`, "the decision model did not answer"}},
		"masked": {"0", "0", 200, strings.Replace(prompt, "PRIVATE", mask, 1), []string{`"guard.prompt_masked","value":{"stringValue":"true"}`}},
		"skip":   {"0", "0", 200, toolResult, []string{`"skip"`, "not a user's"}},
	} {
		t.Run(name, func(t *testing.T) {
			span, raw := sentSpan(t, newFakeModel(t, answers(c.hate, c.injection), c.status, 0), "operator", c.body, parent)
			if span["traceId"] != traceID || span["parentSpanId"] != callSpan || !strings.Contains(raw, `"guard.call_span_id"`) || !strings.Contains(raw, `"guard.phase","value":{"stringValue":"input"}`) {
				t.Fatalf("not on the call's trace: %s", raw)
			}
			for _, want := range c.want {
				if !strings.Contains(raw, want) {
					t.Errorf("no %s in %s", want, raw)
				}
			}
			if strings.Contains(raw, "PRIVATE") {
				t.Errorf("the span quotes the message: %s", raw)
			}
		})
	}
}

func TestNoSpanWithoutATrace(t *testing.T) {
	for _, parent := range []string{"", "00-short-01", "00-" + traceID + "-" + callSpan + "-00"} {
		if span, _ := sentSpan(t, newFakeModel(t, answers("0", "0"), 200, 0), "operator", prompt, parent); span != nil {
			t.Errorf("%q: sent %v", parent, span)
		}
	}
}

func TestADeadCollectorDoesNotHoldTheCall(t *testing.T) {
	block := make(chan struct{})
	collector := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { <-block }))
	defer collector.Close()
	logged := captureLog(t)
	tracer := NewTracer(collector.URL)
	// A sender that outlives this test would write into the log of the next one.
	defer func() {
		close(block)
		for range maxPending {
			tracer.pending <- struct{}{}
		}
	}()
	start := time.Now()
	for range maxPending + 5 {
		tracer.Send(readPosition("00-"+traceID+"-"+callSpan+"-01"), start, result{outcome: outcomePass})
	}
	if took := time.Since(start); took > time.Second {
		t.Errorf("sending took %s", took)
	}
	if dropped := strings.Count(logged.String(), "too many are waiting"); dropped != 5 {
		t.Errorf("%d spans dropped, want 5", dropped)
	}
}

func TestAReusedVerdictKeepsItsScores(t *testing.T) {
	const parent = "00-" + traceID + "-" + callSpan + "-01"
	spans := make(chan string, 2)
	collector := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		raw, _ := io.ReadAll(r.Body)
		spans <- string(raw)
	}))
	defer collector.Close()
	logged := captureLog(t)
	g := newGuard(newFakeModel(t, answers("0.9", "0"), 200, 0))
	g.Tracer = NewTracer(collector.URL)
	for range 2 {
		req := httptest.NewRequest(http.MethodPost, "/request", strings.NewReader(prompt))
		req.Header.Set(traceHeader, parent)
		g.Handler().ServeHTTP(httptest.NewRecorder(), req)
		if raw := <-spans; !strings.Contains(raw, "hate=0.90 (block)") || !strings.Contains(raw, `"hate=0.90, injection=0.00"`) {
			t.Errorf("no hits or scores: %s", raw)
		}
	}
	if !strings.Contains(logged.String(), `"trace_id":"`+traceID+`"`) {
		t.Errorf("no trace id in the log: %s", logged)
	}
}

func TestTheModelCallAndTheLogPointAtTheCheck(t *testing.T) {
	logged := captureLog(t)
	m := newFakeModel(t, answers("0", "0"), 200, 0)
	span, _ := sentSpan(t, m, "operator", prompt, "00-"+traceID+"-"+callSpan+"-01")
	id, _ := span["spanId"].(string)
	if want := "00-" + traceID + "-" + id + "-01"; id == "" || m.parent != want {
		t.Errorf("the model got %q, want %q", m.parent, want)
	}
	if !strings.Contains(logged.String(), `"span_id":"`+id+`"`) {
		t.Errorf("the log lacks span %s: %s", id, logged)
	}
	call(t, m, "operator", strings.Replace(prompt, "PRIVATE", "OTHER", 1))
	if m.parent != "" {
		t.Errorf("a call without a trace sent %q", m.parent)
	}
}

func TestARepeatedPromptIsLoggedOnItsOwnTrace(t *testing.T) {
	const second = "1bf7651916cd43dd8448eb211c80319c"
	for name, m := range map[string]*fakeModel{
		`"msg":"checked"`:     newFakeModel(t, answers("0.9", "0"), 200, 0),
		`"msg":"not checked"`: newFakeModel(t, "no", 500, 0),
	} {
		logged := captureLog(t)
		g := newGuard(m)
		for _, trace := range []string{traceID, second} {
			r := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(prompt))
			r.Header.Set(traceHeader, "00-"+trace+"-"+callSpan+"-01")
			g.checkPrompt(httptest.NewRecorder(), r)
		}
		lines := strings.Split(strings.TrimSpace(logged.String()), "\n")
		if len(m.asked) != 1 || len(lines) != 2 {
			t.Fatalf("%s: %d calls, log %q", name, len(m.asked), lines)
		}
		if last := lines[1]; !strings.Contains(last, name) || !strings.Contains(last, second) || !strings.Contains(last, `"reused":true`) || !strings.Contains(last, `"phase":"input"`) {
			t.Errorf("second line = %s", last)
		}
	}
}
