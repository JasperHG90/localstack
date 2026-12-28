package orchestrator

import (
	"context"
	"fmt"
	"io"
	"iter"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"
	"github.com/a2aproject/a2a-go/v2/a2asrv"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

// held is an agent that answers a task once release is closed.
type held struct {
	release chan struct{}
	got     atomic.Int32
}

func (h *held) Execute(ctx context.Context, call *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(yield func(a2a.Event, error) bool) {
		h.got.Add(1)
		if !yield(a2a.NewSubmittedTask(call, call.Message), nil) {
			return
		}
		select {
		case <-ctx.Done():
			return
		case <-h.release:
		}
		if yield(a2a.NewArtifactEvent(call, a2a.NewTextPart("Items filed: 7.")), nil) {
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateCompleted, nil), nil)
		}
	}
}

func (h *held) Cancel(context.Context, *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(func(a2a.Event, error) bool) {}
}

// restartable is an agent's address, whose program can be replaced.
type restartable struct {
	*httptest.Server
	handler atomic.Pointer[http.Handler]
}

func (r *restartable) run(h *held) {
	handler := a2asrv.NewJSONRPCHandler(a2asrv.NewHandler(h))
	r.handler.Store(&handler)
}

func serveAgent(t *testing.T, h *held) *restartable {
	r := &restartable{}
	r.run(h)
	r.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) { (*r.handler.Load()).ServeHTTP(w, req) }))
	t.Cleanup(r.Close)
	return r
}

type fixture struct {
	o     *Orchestrator
	srv   *httptest.Server
	model *testkit.FakeModel
	tool  string // what the model calls next
}

func start(t *testing.T, diagnosticianURL, maintainerURL string) *fixture {
	t.Helper()
	f := &fixture{}
	f.model = testkit.NewFakeModel(t, func(request string) string {
		if strings.Contains(request, `"role":"tool"`) {
			return `{"role":"assistant","content":"done"}`
		}
		return testkit.CallTool(f.tool, `{"question":"why?","component":"web"}`)
	})
	env := map[string]string{
		"PUBLIC_URL": "http://agent.test", "CALLERS_FILE": testkit.TokenFile(t, testkit.Callers),
		"MODEL_URL": f.model.URL + "/v1", "MODEL": "m", "GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"),
		"DIAGNOSTICIAN_URL": diagnosticianURL, "DIAGNOSTICIAN_TOKEN_FILE": testkit.TokenFile(t, "d"),
		"MAINTAINER_URL": maintainerURL, "MAINTAINER_TOKEN_FILE": testkit.TokenFile(t, "m"),
		"REPORT_URL": "http://127.0.0.1:1", "REPORT_SECRET_FILE": testkit.TokenFile(t, reportSecret),
	}
	var err error
	if f.o, err = New(t.Context(), env); err != nil {
		t.Fatal(err)
	}
	handler, err := NewHandler(t.Context(), env, f.o)
	if err != nil {
		t.Fatal(err)
	}
	f.srv = httptest.NewServer(handler)
	t.Cleanup(f.srv.Close)
	return f
}

// ask lets the model call tool, and returns what the model was told by it.
func (f *fixture) ask(t *testing.T, tool string) string {
	t.Helper()
	f.tool = tool
	_, body := testkit.RPC(t, f.srv, "operator", "SendMessage", testkit.Question("go"))
	if !strings.Contains(body, "TASK_STATE_COMPLETED") {
		t.Fatalf("%s: %s", tool, body)
	}
	return f.model.Requests[len(f.model.Requests)-1]
}

func expect(t *testing.T, got, want string) {
	t.Helper()
	if !strings.Contains(got, want) {
		t.Fatalf("no %q in %s", want, got)
	}
}

func TestAMaintainerTaskIsStartedAndAskedForLater(t *testing.T) {
	maintainer := &held{release: make(chan struct{})}
	f := start(t, "http://127.0.0.1:1", serveAgent(t, maintainer).URL)
	expect(t, f.ask(t, "maintainer_result"), "Nothing was given to the maintainer")
	asked := time.Now()
	expect(t, f.ask(t, "start_update_check"), "started. Ask for the result later")
	if took := time.Since(asked); took > 5*time.Second {
		t.Errorf("starting a check took %s", took)
	}
	expect(t, f.ask(t, "maintainer_result"), "is still running")
	expect(t, f.ask(t, "start_update"), "does one thing at a time")
	if got := maintainer.got.Load(); got != 1 {
		t.Errorf("the maintainer got %d tasks", got)
	}
	close(maintainer.release)
	for range 50 {
		if got := f.ask(t, "maintainer_result"); strings.Contains(got, "Items filed: 7.") {
			expect(t, f.ask(t, "start_update"), "started. Ask for the result later")
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
	t.Fatal("the answer never came")
}

func TestALostCheckIsReportedAsLost(t *testing.T) {
	before, after := &held{release: make(chan struct{})}, &held{release: make(chan struct{})}
	agent := serveAgent(t, before)
	f := start(t, "http://127.0.0.1:1", agent.URL)
	f.ask(t, "start_update_check")
	agent.run(after)
	got := f.ask(t, "maintainer_result")
	expect(t, got, "was lost, because the maintainer restarted")
	expect(t, got, "can be started again")
	expect(t, f.ask(t, "start_update_check"), "started. Ask for the result later")
	if after.got.Load() != 1 {
		t.Error("the new check did not reach the maintainer")
	}
}

func TestASlowDiagnosisStillGetsAnAnswer(t *testing.T) {
	if answerTime <= 0 || answerTime >= server.RunTimeout {
		t.Fatalf("a diagnosis gets %s of the %s", server.RunTimeout-answerTime, server.RunTimeout)
	}
	slow := &held{release: make(chan struct{})}
	time.AfterFunc(5*time.Second, func() { close(slow.release) }) // so that a wrong limit fails and does not hang
	f := start(t, serveAgent(t, slow).URL, "http://127.0.0.1:1")
	if f.o.AnswerTime != answerTime {
		t.Errorf("the program keeps %s for the answer", f.o.AnswerTime)
	}
	f.o.AnswerTime = server.RunTimeout - 300*time.Millisecond
	expect(t, f.ask(t, "diagnose"), "did not arrive in time")
}

func TestTheOrchestratorRefusesHermes(t *testing.T) {
	f := start(t, "http://127.0.0.1:1", "http://127.0.0.1:1")
	if code, body := testkit.RPC(t, f.srv, "operator", "ListTasks", `{}`); code != http.StatusOK {
		t.Fatalf("the operator got %d %s", code, body)
	}
	for method, params := range map[string]string{"ListTasks": `{}`, "SendMessage": testkit.Question("hello")} {
		if code, body := testkit.RPC(t, f.srv, "hermes", method, params); code != http.StatusForbidden {
			t.Errorf("hermes got %d on %s: %s", code, method, body)
		}
	}
}

// inMemory answers for the maintainer without a socket, which a test with a clock
// of its own cannot wait on.
type inMemory struct{ sent atomic.Int32 }

func (m *inMemory) RoundTrip(r *http.Request) (*http.Response, error) {
	body, _ := io.ReadAll(r.Body)
	task := `{"id":"t","contextId":"c","status":{"state":"TASK_STATE_COMPLETED"}}`
	if strings.Contains(string(body), `"SendMessage"`) {
		m.sent.Add(1)
		task = `{"task":` + task + `}`
		if !strings.Contains(string(body), `"text":"check"`) {
			return nil, fmt.Errorf("not a check: %s", body)
		}
	}
	return &http.Response{
		StatusCode: http.StatusOK, Header: http.Header{"Content-Type": {"application/json"}},
		Body: io.NopCloser(strings.NewReader(`{"jsonrpc":"2.0","id":"1","result":` + task + `}`)),
	}, nil
}

func TestTheCheckStartsAtItsWeekdayAndHour(t *testing.T) {
	local := time.Local
	time.Local = time.FixedZone("elsewhere", 5*60*60)
	defer func() { time.Local = local }()

	at, err := ParseCheckTime("Mon 06:00")
	if err != nil {
		t.Fatal(err)
	}
	monday := time.Date(2000, 1, 3, 6, 0, 0, 0, time.UTC)
	const week = 7 * 24 * time.Hour
	type look struct {
		at   time.Time
		want int
	}
	for name, c := range map[string]struct {
		started time.Time
		looks   []look
	}{
		"running all along": {monday.Add(-30 * time.Hour), []look{
			{monday.Add(-time.Second), 0}, {monday.Add(time.Minute), 1}, {monday.Add(time.Hour), 1},
			{monday.Add(week - time.Second), 1}, {monday.Add(week + time.Minute), 2},
		}},
		"started half an hour late": {monday.Add(30 * time.Minute), []look{
			{monday.Add(week - time.Second), 0}, {monday.Add(week + time.Minute), 1},
		}},
	} {
		f := start(t, "http://127.0.0.1:1", "http://127.0.0.1:1")
		synctest.Test(t, func(t *testing.T) {
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			maintainer := &inMemory{}
			client, err := a2aclient.NewFromEndpoints(ctx,
				[]*a2a.AgentInterface{a2a.NewAgentInterface("http://maintainer.test", a2a.TransportProtocolJSONRPC)},
				a2aclient.WithJSONRPCTransport(&http.Client{Transport: maintainer}))
			if err != nil {
				t.Fatal(err)
			}
			f.o.Maintainer = client
			f.o.Reports.Client = &http.Client{Transport: &hermes{}}
			time.Sleep(time.Until(c.started))
			go at.Run(ctx, f.o.Check)
			for _, look := range c.looks {
				time.Sleep(time.Until(look.at))
				synctest.Wait()
				if got := int(maintainer.sent.Load()); got != look.want {
					t.Errorf("%s: %d checks by %s, not %d", name, got, look.at, look.want)
				}
			}
			cancel()
			time.Sleep(2 * watchEvery) // the last check is still being watched
		})
		if len(f.model.Requests) != 0 {
			t.Errorf("%s: the schedule asked the model", name)
		}
	}
}

func TestAMissedCheckIsReported(t *testing.T) {
	maintainer := &held{release: make(chan struct{})}
	agent := serveAgent(t, maintainer)
	f := start(t, "http://127.0.0.1:1", agent.URL)
	f.ask(t, "start_update")
	f.o.Check(t.Context())
	got := f.ask(t, "maintainer_result")
	expect(t, got, "The scheduled check of")
	expect(t, got, "did not start")
	close(maintainer.release)
	agent.run(&held{release: make(chan struct{})})
	f.o.Check(t.Context())
	if got := f.ask(t, "maintainer_result"); strings.Contains(got, "did not start") {
		t.Errorf("a check that did start is reported as missed: %s", got)
	}
}

func TestTheOrchestratorsModelCallsNameTheirConversation(t *testing.T) {
	f := start(t, "http://127.0.0.1:1", "http://127.0.0.1:1")
	f.ask(t, "maintainer_result")
	for _, got := range f.model.Sessions {
		if got != Name+"/operator/shared" {
			t.Errorf("session %q", got)
		}
	}
}
