package diagnostician

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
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

func (f *fakeCluster) cluster(t *testing.T) *Cluster {
	nomad := api.New(f.URL, api.TokenClient("X-Nomad-Token", "", testkit.TokenFile(t, "nomad-token"), time.Second))
	return &Cluster{
		OpenObserve: api.New(f.URL+"/api/default", api.TokenClient("Authorization", "Basic ", testkit.TokenFile(t, "agent@lab:secret"), time.Second)),
		Nomad:       &nomad,
	}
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
	wants(testkit.Text(t, out, err), "radxa", `"Failed":3`)
	out, err = c.nomadStatus(ctx, statusInput{Job: "web"})
	got := testkit.Text(t, out, err)
	wants(got, "OOM Killed", `"Restarts":3`)
	if strings.Index(got, alloc) > strings.Index(got, `"old"`) {
		t.Error("the newest allocation is not first")
	}
	if last := f.calls[len(f.calls)-1]; last != "GET /v1/job/web/allocations nomad-token" {
		t.Errorf("asked Nomad: %s", last)
	}
	out, err = c.searchLogs(ctx, logsInput{Stream: "nomad", Task: "web"})
	wants(testkit.Text(t, out, err), "out of memory", "2025-12-24T10:00:00Z")
	if last := f.calls[len(f.calls)-1]; !strings.HasSuffix(last, " Basic YWdlbnRAbGFiOnNlY3JldA==") {
		t.Errorf("no login on %s", last)
	}
	wants(f.body, `"size":50`, "task = 'web'")
	out, err = c.queryMetrics(ctx, metricsInput{Query: "up", Minutes: 60})
	wants(testkit.Text(t, out, err), `"job":"nomad"`)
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

func serve(t *testing.T, m *testkit.FakeModel, f *fakeCluster) *httptest.Server {
	return serveWith(t, m, f, testMemory(t))
}

func serveWith(t *testing.T, m *testkit.FakeModel, f *fakeCluster, facts *memory.Memory) *httptest.Server {
	tools, err := f.cluster(t).Tools()
	if err != nil {
		t.Fatal(err)
	}
	diagnose, err := agent.New(context.Background(), m.Config(t), Name, instruction, tools, 20)
	if err != nil {
		t.Fatal(err)
	}
	callers, err := server.LoadCallers(testkit.TokenFile(t, testkit.Callers))
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(newServer(diagnose, callers, "https://gateway.test/a2a/cluster", facts, &alerts{}))
	t.Cleanup(srv.Close)
	return srv
}

func TestQuestionToAnswerOverA2A(t *testing.T) {
	f := newFakeCluster(t)
	m := testkit.NewFakeModel(t, func(request string) string {
		switch {
		case strings.Contains(request, "OOM Killed"):
			return `{"role":"assistant","content":"web runs out of memory"}`
		case strings.Contains(request, "HTTP 403"):
			return testkit.CallTool("nomad_status", `{"job":"web"}`)
		}
		return testkit.CallTool("nomad_status", `{"job":"missing"}`) // fails, and must not end the run
	})
	srv := serve(t, m, f)
	code, body := testkit.RPC(t, srv, "operator", "SendMessage", testkit.Question("why is web down?"))
	if code != 200 || !strings.Contains(body, "TASK_STATE_COMPLETED") || !strings.Contains(body, "web runs out of memory") {
		t.Fatalf("%d %s", code, body)
	}
}

func TestCallersAreKeptApart(t *testing.T) {
	m := testkit.NewFakeModel(t, func(string) string { return `{"role":"assistant","content":"fine"}` })
	srv := serve(t, m, newFakeCluster(t))
	if code, _ := testkit.RPC(t, srv, "stranger", "SendMessage", testkit.Question("hi")); code != http.StatusUnauthorized {
		t.Fatalf("a stranger got %d", code)
	}
	_, body := testkit.RPC(t, srv, "hermes", "SendMessage", testkit.Question("first secret"))
	var sent struct {
		Result struct{ Task struct{ ID string } }
	}
	if err := json.Unmarshal([]byte(body), &sent); err != nil || sent.Result.Task.ID == "" {
		t.Fatalf("%v %s", err, body)
	}
	testkit.RPC(t, srv, "hermes", "SendMessage", testkit.Question("second"))
	if last := m.Requests[len(m.Requests)-1]; !strings.Contains(last, "first secret") {
		t.Error("hermes lost its own conversation")
	}
	testkit.RPC(t, srv, "operator", "SendMessage", testkit.Question("third"))
	if last := m.Requests[len(m.Requests)-1]; strings.Contains(last, "first secret") {
		t.Error("operator's prompt holds hermes's conversation")
	}
	get := fmt.Sprintf(`{"id":"%s"}`, sent.Result.Task.ID)
	if _, body := testkit.RPC(t, srv, "hermes", "GetTask", get); !strings.Contains(body, "first secret") {
		t.Errorf("hermes cannot read its own task: %s", body)
	}
	if _, body := testkit.RPC(t, srv, "operator", "GetTask", get); strings.Contains(body, "first secret") {
		t.Errorf("operator read hermes's task: %s", body)
	}
	if _, body := testkit.RPC(t, srv, "hermes", "ListTasks", `{}`); !strings.Contains(body, "not supported") {
		t.Errorf("a caller can list tasks: %s", body)
	}
}

func TestAFailedRunSaysSoWithoutTheCause(t *testing.T) {
	m := testkit.NewFakeModel(t, func(string) string { return `{"role":"assistant","content":""}` })
	_, body := testkit.RPC(t, serve(t, m, newFakeCluster(t)), "hermes", "SendMessage", testkit.Question("hi"))
	if !strings.Contains(body, "TASK_STATE_FAILED") || strings.Contains(body, "no answer") {
		t.Fatal(body)
	}
}

func TestEmbedderKeepsTheOrder(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.WriteString(w, `{"data":[{"index":1,"embedding":[2]},{"index":0,"embedding":[1]}]}`)
	}))
	defer srv.Close()
	embed := memory.Embedder(api.New(srv.URL, srv.Client()), "embark/embedding")
	if got, err := embed(context.Background(), []string{"a", "b"}); err != nil || got[0][0] != 1 || got[1][0] != 2 {
		t.Error(got, err)
	}
	if _, err := embed(context.Background(), []string{"a", "b", "c"}); err == nil {
		t.Error("a missing vector passed")
	}
}
