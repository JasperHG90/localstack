package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

const alloc = "11111111-2222-3333-4444-555555555555"

// fakeCluster fakes OpenObserve and Nomad and records what they were asked.
type fakeCluster struct {
	*httptest.Server
	mu    sync.Mutex
	calls []string
	body  string
}

func newFakeCluster(t *testing.T) *fakeCluster {
	f := &fakeCluster{}
	f.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		f.mu.Lock()
		f.calls = append(f.calls, r.Method+" "+r.URL.String()+" "+r.Header.Get("X-Nomad-Token")+r.Header.Get("Authorization"))
		if r.Method == "POST" {
			body, _ := io.ReadAll(r.Body)
			f.body = string(body)
		}
		f.mu.Unlock()
		switch r.URL.Path {
		case "/v1/nodes":
			io.WriteString(w, `[{"Name":"radxa","Status":"ready","SchedulingEligibility":"eligible"}]`)
		case "/v1/jobs":
			io.WriteString(w, `[{"Name":"web","Type":"service","Status":"running","JobSummary":{"Summary":{"web":{"Running":1,"Failed":3,"Lost":0}}}}]`)
		case "/v1/job/web/allocations":
			fmt.Fprintf(w, `[{"ID":"old","CreateTime":1},{"ID":"%s","NodeName":"radxa","TaskGroup":"web","ClientStatus":"failed","CreateTime":2,"TaskStates":{"web":{"State":"dead","Failed":true,"Restarts":3,"Events":[{"Time":1,"Type":"Terminated","DisplayMessage":"OOM Killed"}]}}}]`, alloc)
		case "/api/default/_search":
			io.WriteString(w, `{"hits":[{"_timestamp":1766570400000000,"host":"radxa","task":"web","body":"out of memory"}]}`)
		case "/api/default/prometheus/api/v1/query", "/api/default/prometheus/api/v1/query_range":
			io.WriteString(w, `{"status":"success","data":{"resultType":"vector","result":[{"metric":{"job":"nomad"},"value":[1,"1"]}]}}`)
		default:
			http.Error(w, "nope", http.StatusForbidden)
		}
	}))
	t.Cleanup(f.Close)
	return f
}

func tokenFile(t *testing.T, token string) string {
	path := filepath.Join(t.TempDir(), "token")
	if err := os.WriteFile(path, []byte(token+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

func (f *fakeCluster) cluster(t *testing.T) *Cluster {
	return &Cluster{
		OpenObserve: API{f.URL + "/api/default", tokenClient("Authorization", "Basic ", tokenFile(t, "agent@lab:secret"), time.Second)},
		Nomad:       &API{f.URL, tokenClient("X-Nomad-Token", "", tokenFile(t, "nomad-token"), time.Second)},
	}
}

func text(t *testing.T, out any, err error) string {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
	if s, ok := out.(string); ok {
		return s
	}
	body, _ := json.Marshal(out)
	return string(body)
}

func TestToolsReportWhatIsWrong(t *testing.T) {
	f, ctx := newFakeCluster(t), context.Background()
	c := f.cluster(t)
	wants := func(got string, wants ...string) {
		t.Helper()
		for _, want := range wants {
			if !strings.Contains(got, want) {
				t.Errorf("%q is missing from %s", want, got)
			}
		}
	}
	out, err := c.nomadStatus(ctx, statusInput{})
	wants(text(t, out, err), "radxa", `"Failed":3`)
	out, err = c.nomadStatus(ctx, statusInput{Job: "web"})
	got := text(t, out, err)
	wants(got, "OOM Killed", `"Restarts":3`)
	if strings.Index(got, alloc) > strings.Index(got, `"old"`) {
		t.Error("the newest allocation is not first")
	}
	if last := f.calls[len(f.calls)-1]; last != "GET /v1/job/web/allocations nomad-token" {
		t.Errorf("asked Nomad: %s", last)
	}
	out, err = c.searchLogs(ctx, logsInput{Stream: "nomad", Task: "web"})
	wants(text(t, out, err), "out of memory", "2025-12-24T10:00:00Z")
	if last := f.calls[len(f.calls)-1]; !strings.HasSuffix(last, " Basic YWdlbnRAbGFiOnNlY3JldA==") {
		t.Errorf("no login on %s", last)
	}
	wants(f.body, `"size":50`, "task = 'web'")
	out, err = c.queryMetrics(ctx, metricsInput{Query: "up", Minutes: 60})
	wants(text(t, out, err), `"job":"nomad"`)
}

func TestLogQueriesStayInTheirStreams(t *testing.T) {
	sql, err := logsSQL(logsInput{Stream: "nomad", Contains: "x') OR 1=1 --"})
	if err != nil || !strings.Contains(sql, "'x'') OR 1=1 --')") {
		t.Errorf("%v %s", err, sql)
	}
	for _, in := range []logsInput{
		{Stream: "default"},
		{Stream: `nomad" UNION SELECT * FROM "default`},
		{Stream: "journal", Task: "web"},
		{Stream: "nomad", CountBy: "body, count(*)"},
	} {
		if sql, err := logsSQL(in); err == nil {
			t.Errorf("%+v gave %s", in, sql)
		}
	}
}

func TestNomadIsOnlyThereWhenConfigured(t *testing.T) {
	c := newFakeCluster(t).cluster(t)
	with, err1 := c.Tools()
	c.Nomad = nil
	without, err2 := c.Tools()
	if err1 != nil || err2 != nil || len(with) != 3 || len(without) != 2 {
		t.Fatal(len(with), len(without), err1, err2)
	}
}

func TestTokenIsReadAgainAndStaysOffRedirects(t *testing.T) {
	var seen []string
	other := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { t.Error("followed a redirect") }))
	defer other.Close()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen = append(seen, r.Header.Get("X-Nomad-Token"))
		http.Redirect(w, r, other.URL, http.StatusFound)
	}))
	defer srv.Close()
	file := tokenFile(t, "one")
	api := API{srv.URL, tokenClient("X-Nomad-Token", "", file, time.Second)}
	api.get(context.Background(), "/", nil)
	os.WriteFile(file, []byte("two"), 0o600)
	if _, err := api.get(context.Background(), "/", nil); err == nil {
		t.Error("a redirect passed for an answer")
	}
	if strings.Join(seen, ",") != "one,two" {
		t.Errorf("tokens sent: %v", seen)
	}
}

// model plays back replies and keeps the requests it got.
type fakeModel struct {
	*httptest.Server
	mu       sync.Mutex
	requests []string
}

func newFakeModel(t *testing.T, reply func(request string) string) *fakeModel {
	m := &fakeModel{}
	m.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		m.mu.Lock()
		m.requests = append(m.requests, string(body))
		m.mu.Unlock()
		if r.Header.Get("Authorization") != "Bearer model-token" {
			http.Error(w, "no", http.StatusUnauthorized)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprintf(w, `{"id":"x","object":"chat.completion","model":"m","choices":[{"index":0,"message":%s,"finish_reason":"stop"}]}`, reply(string(body)))
	}))
	t.Cleanup(m.Close)
	return m
}

func (m *fakeModel) config(t *testing.T) ModelConfig {
	return ModelConfig{m.URL + "/v1", "m", tokenClient("Authorization", "Bearer ", tokenFile(t, "model-token"), time.Second)}
}

func callTool(name, args string) string {
	quoted, _ := json.Marshal(args)
	return fmt.Sprintf(`{"role":"assistant","content":"","tool_calls":[{"id":"c1","type":"function","function":{"name":"%s","arguments":%s}}]}`, name, quoted)
}

func serve(t *testing.T, m *fakeModel, f *fakeCluster) *httptest.Server {
	return serveWith(t, m, f, testMemory(t))
}

func serveWith(t *testing.T, m *fakeModel, f *fakeCluster, memory *Memory) *httptest.Server {
	tools, err := f.cluster(t).Tools()
	if err != nil {
		t.Fatal(err)
	}
	agent, err := NewAgent(context.Background(), m.config(t), "cluster-agent", diagnoseInstruction, tools, 20)
	if err != nil {
		t.Fatal(err)
	}
	callers, err := LoadCallers(tokenFile(t, "hermes:hermes-token-0123456789\noperator:operator-token-0123456789"))
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(NewServer(agent, nil, callers, diagnoseCard("https://gateway.test/a2a/cluster"), memory))
	t.Cleanup(srv.Close)
	return srv
}

func rpc(t *testing.T, srv *httptest.Server, caller, method, params string) (int, string) {
	t.Helper()
	req, _ := http.NewRequest("POST", srv.URL+"/", strings.NewReader(fmt.Sprintf(`{"jsonrpc":"2.0","id":1,"method":"%s","params":%s}`, method, params)))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("A2A-Version", "1.0")
	req.Header.Set("Authorization", "Bearer "+caller+"-token-0123456789")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(body)
}

func question(text string) string {
	return fmt.Sprintf(`{"message":{"messageId":"m","role":"ROLE_USER","contextId":"shared","parts":[{"text":"%s"}]}}`, text)
}

func TestQuestionToAnswerOverA2A(t *testing.T) {
	f := newFakeCluster(t)
	m := newFakeModel(t, func(request string) string {
		switch {
		case strings.Contains(request, "OOM Killed"):
			return `{"role":"assistant","content":"web runs out of memory"}`
		case strings.Contains(request, "HTTP 403"):
			return callTool("nomad_status", `{"job":"web"}`)
		}
		return callTool("nomad_status", `{"job":"missing"}`) // fails, and must not end the run
	})
	srv := serve(t, m, f)
	code, body := rpc(t, srv, "hermes", "SendMessage", question("why is web down?"))
	if code != 200 || !strings.Contains(body, "TASK_STATE_COMPLETED") || !strings.Contains(body, "web runs out of memory") {
		t.Fatalf("%d %s", code, body)
	}
}

func TestCallersAreKeptApart(t *testing.T) {
	m := newFakeModel(t, func(string) string { return `{"role":"assistant","content":"fine"}` })
	srv := serve(t, m, newFakeCluster(t))
	if code, _ := rpc(t, srv, "stranger", "SendMessage", question("hi")); code != http.StatusUnauthorized {
		t.Fatalf("a stranger got %d", code)
	}
	_, body := rpc(t, srv, "hermes", "SendMessage", question("first secret"))
	var sent struct {
		Result struct{ Task struct{ ID string } }
	}
	if err := json.Unmarshal([]byte(body), &sent); err != nil || sent.Result.Task.ID == "" {
		t.Fatalf("%v %s", err, body)
	}
	rpc(t, srv, "hermes", "SendMessage", question("second"))
	if last := m.requests[len(m.requests)-1]; !strings.Contains(last, "first secret") {
		t.Error("hermes lost its own conversation")
	}
	rpc(t, srv, "operator", "SendMessage", question("third"))
	if last := m.requests[len(m.requests)-1]; strings.Contains(last, "first secret") {
		t.Error("operator's prompt holds hermes's conversation")
	}
	get := fmt.Sprintf(`{"id":"%s"}`, sent.Result.Task.ID)
	if _, body := rpc(t, srv, "hermes", "GetTask", get); !strings.Contains(body, "first secret") {
		t.Errorf("hermes cannot read its own task: %s", body)
	}
	if _, body := rpc(t, srv, "operator", "GetTask", get); strings.Contains(body, "first secret") {
		t.Errorf("operator read hermes's task: %s", body)
	}
	if _, body := rpc(t, srv, "operator", "ListTasks", `{}`); strings.Contains(body, "first secret") {
		t.Errorf("operator listed hermes's task: %s", body)
	}
}

func TestAFailedRunSaysSoWithoutTheCause(t *testing.T) {
	m := newFakeModel(t, func(string) string { return `{"role":"assistant","content":""}` })
	_, body := rpc(t, serve(t, m, newFakeCluster(t)), "hermes", "SendMessage", question("hi"))
	if !strings.Contains(body, "TASK_STATE_FAILED") || strings.Contains(body, "no answer") {
		t.Fatal(body)
	}
}

func TestEmbedderKeepsTheOrder(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.WriteString(w, `{"data":[{"index":1,"embedding":[2]},{"index":0,"embedding":[1]}]}`)
	}))
	defer srv.Close()
	embed := Embedder(API{srv.URL, srv.Client()}, "embark/embedding")
	if got, err := embed(context.Background(), []string{"a", "b"}); err != nil || got[0][0] != 1 || got[1][0] != 2 {
		t.Error(got, err)
	}
	if _, err := embed(context.Background(), []string{"a", "b", "c"}); err == nil {
		t.Error("a missing vector passed")
	}
}
