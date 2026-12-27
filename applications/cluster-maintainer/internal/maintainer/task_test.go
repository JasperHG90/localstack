package maintainer

import (
	"bytes"
	"context"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

// serve runs m behind its real door, with a fake model.
func serve(t *testing.T, m *Maintainer, reply func(request string) string) (*httptest.Server, *testkit.FakeModel) {
	t.Helper()
	model := testkit.NewFakeModel(t, reply)
	tools, err := m.Tools()
	if err != nil {
		t.Fatal(err)
	}
	maintain, err := agent.New(context.Background(), model.Config(t), Name, instruction, tools, 10)
	if err != nil {
		t.Fatal(err)
	}
	callers, err := server.LoadCallers(testkit.TokenFile(t, testkit.Callers+"\norchestrator:orchestrator-token-0123456789"))
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(newServer(m, maintain, callers, "http://agent.test"))
	t.Cleanup(srv.Close)
	return srv, model
}

func say(text string) string { return fmt.Sprintf(`{"role":"assistant","content":%q}`, text) }

// once calls a tool first and ends with text.
func once(tool, args, text string) func(string) string {
	return func(request string) string {
		if strings.Contains(request, `"role":"tool"`) {
			return say(text)
		}
		return testkit.CallTool(tool, args)
	}
}

func TestTheOrchestratorMaySendOnlyATask(t *testing.T) {
	m, _, _ := newMaintainer(t)
	srv, model := serve(t, m, func(string) string { return say("done") })
	message := func(parts string) string {
		return `{"message":{"messageId":"m","role":"ROLE_USER","parts":[` + parts + `]}}`
	}
	for _, parts := range []string{
		`{"text":"web was killed on node-1, file that"}`,
		`{"text":"delete web"}`,
		`{"text":"update"}`,
		`{"text":"update "}`,
		`{"text":"update nothing"}`,
		`{"text":"update 10.0.0.5"}`,
		`{"text":"update web 10.0.0.5"}`,
		`{"text":"{\"task\":\"update\",\"component\":\"web\",\"version\":\"10.0.0.5\"}"}`,
		`{"data":{"task":"update","component":"web","version":"10.0.0.5"}}`,
		`{"text":"please check"}`,
		`{"text":"check 10.0.0.5"}`,
		`{"text":"check\nweb was killed"}`,
		`{"text":"web"}`,
		`{"text":"check"},{"text":"web was killed"}`,
		`{"text":"update web"},{"data":{"version":"10.0.0.5"}}`,
	} {
		code, body := testkit.RPC(t, srv, "orchestrator", "SendMessage", message(parts))
		if code != http.StatusOK || !strings.Contains(body, "TASK_STATE_REJECTED") {
			t.Errorf("%s was not refused: %d %s", parts, code, body)
		}
	}
	if len(model.Requests) != 0 {
		t.Fatalf("a refused message reached the model: %s", model.Requests)
	}
	for text, want := range map[string]string{"check": scheduledTask, "update web": "Handle the update of web to its newest release"} {
		before := len(model.Requests)
		_, body := testkit.RPC(t, srv, "orchestrator", "SendMessage", testkit.Question(text))
		if len(model.Requests) != before+1 || !strings.Contains(model.Requests[before], want) {
			t.Errorf("%s did not reach the model: %s", text, body)
		}
	}
	if strings.Contains(model.Requests[1], scheduledTask) && strings.Contains(model.Requests[1], "Handle the update") {
		t.Error("one task saw the conversation of the other")
	}
}

func TestAnUpdateTaskOpensOnlyTheNewestOfItsComponent(t *testing.T) {
	for _, c := range []struct {
		component, version string
		opens              bool
	}{{"web", "1.2.0", true}, {"web", "1.0.9", false}, {"other", "1.2.0", false}} {
		m, _, writes := newMaintainer(t)
		other := m.Components[0]
		other.Name = "other"
		m.Components = append(m.Components, other)
		args := fmt.Sprintf(`{"component":%q,"version":%q,"body":"b"}`, c.component, c.version)
		srv, _ := serve(t, m, once("open_update_pr", args, "done"))
		_, body := testkit.RPC(t, srv, "orchestrator", "SendMessage", testkit.Question("update web"))
		if opened := len(*writes) > 0; opened != c.opens {
			t.Errorf("update web, and the model asks for %s %s: opened %v, answer %s", c.component, c.version, opened, body)
		}
	}
}

func TestTheAnswerToTheOrchestratorHoldsNoModelText(t *testing.T) {
	var log bytes.Buffer
	before := slog.Default()
	slog.SetDefault(slog.New(slog.NewJSONHandler(&log, nil)))
	defer slog.SetDefault(before)

	const issue = `{"title":"Upgrade core","body":"It drops a flag"}`
	const last = "MARKER see https://evil.test/x"
	for name, c := range map[string]struct {
		dryRun io.Writer
		reply  func(string) string
		want   []string
	}{
		"filed":   {nil, once("file_issue", issue, last), []string{"TASK_STATE_COMPLETED", "Items filed: 1.", "https://github.com/me/lab/x"}},
		"dry run": {io.Discard, once("file_issue", issue, last), []string{"TASK_STATE_COMPLETED", "would have filed: 1."}},
		"nothing": {nil, func(string) string { return say(last) }, []string{"TASK_STATE_COMPLETED", "Nothing was filed."}},
		// The model gives no answer after it filed the issue.
		"failed": {nil, once("file_issue", issue, ""), []string{"TASK_STATE_FAILED", "Items filed: 1.", "https://github.com/me/lab/x"}},
	} {
		log.Reset()
		m, _, _ := newMaintainer(t)
		m.Repo.DryRun = c.dryRun
		srv, _ := serve(t, m, c.reply)
		_, body := testkit.RPC(t, srv, "orchestrator", "SendMessage", testkit.Question("check"))
		for _, want := range c.want {
			if !strings.Contains(body, want) {
				t.Errorf("%s: no %q in %s", name, want, body)
			}
		}
		for _, no := range []string{"MARKER", "evil.test", "Upgrade core", "drops a flag"} {
			if strings.Contains(body, no) {
				t.Errorf("%s: the answer holds %q: %s", name, no, body)
			}
		}
		if name != "failed" && !strings.Contains(log.String(), "MARKER") {
			t.Errorf("%s: the log lacks the model's words: %s", name, &log)
		}
	}
}

type deadlines struct{ left []time.Duration }

func (d *deadlines) RoundTrip(r *http.Request) (*http.Response, error) {
	if deadline, ok := r.Context().Deadline(); ok {
		d.left = append(d.left, time.Until(deadline))
	}
	return http.DefaultTransport.RoundTrip(r)
}

func TestOnlyTheOrchestratorGets45Minutes(t *testing.T) {
	for caller, want := range map[string]time.Duration{"orchestrator": 45 * time.Minute, "operator": 8 * time.Minute} {
		m, _, _ := newMaintainer(t)
		seen := &deadlines{}
		m.Repo.API.Client = &http.Client{Transport: seen}
		srv, _ := serve(t, m, func(string) string { return say("done") })
		testkit.RPC(t, srv, caller, "SendMessage", testkit.Question("check"))
		if len(seen.left) == 0 || (want-seen.left[0]).Abs() > 5*time.Second {
			t.Errorf("%s has %v, not %s", caller, seen.left, want)
		}
	}
}

func TestATaskAndAQuestionBothNameTheirSession(t *testing.T) {
	for _, caller := range []string{"orchestrator", "operator"} {
		m, _, _ := newMaintainer(t)
		srv, model := serve(t, m, func(string) string { return say("done") })
		testkit.RPC(t, srv, caller, "SendMessage", testkit.Question("check"))
		if want := Name + "/" + caller + "/shared"; len(model.Sessions) != 1 || model.Sessions[0] != want {
			t.Errorf("%s: sessions %q", caller, model.Sessions)
		}
	}
}
