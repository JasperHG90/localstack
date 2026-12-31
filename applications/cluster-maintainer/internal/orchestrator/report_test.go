package orchestrator

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/report"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

const reportSecret = "a-secret-that-only-hermes-shares"

// scripted is a maintainer without a socket, which a test with a clock of its own
// cannot wait on.
type scripted struct {
	refuses bool          // every new task
	takes   time.Duration // until a task ends
	ends    string        // the state it then has, or empty when the task is gone
	says    string

	started time.Time
}

func (m *scripted) RoundTrip(r *http.Request) (*http.Response, error) {
	if m.refuses {
		return nil, errors.New("dial 10.0.0.5: connection refused")
	}
	body, _ := io.ReadAll(r.Body)
	state, wrap := "TASK_STATE_WORKING", "%s"
	if strings.Contains(string(body), `"SendMessage"`) {
		m.started, wrap = time.Now(), `{"task":%s}`
	} else if time.Since(m.started) >= m.takes {
		state = m.ends
	}
	answer := `"error":{"code":-32001,"message":"task not found"}`
	if state != "" {
		task := fmt.Sprintf(`{"id":"t","contextId":"c","status":{"state":%q},"artifacts":[{"artifactId":"a","parts":[{"text":%q}]}]}`, state, m.says)
		answer = `"result":` + fmt.Sprintf(wrap, task)
	}
	return &http.Response{
		StatusCode: http.StatusOK, Header: http.Header{"Content-Type": {"application/json"}},
		Body: io.NopCloser(strings.NewReader(`{"jsonrpc":"2.0","id":"1",` + answer + `}`)),
	}, nil
}

// reports lets the orchestrator do work, and returns what the operator got and the counts.
func reports(t *testing.T, m *scripted, h *testkit.Hermes, do func(context.Context, *Orchestrator)) ([]string, string) {
	t.Helper()
	f := after(t, m, h, do)
	resp, err := http.Get(f.srv.URL + "/metrics")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	counts, _ := io.ReadAll(resp.Body)
	return h.Delivered(), string(counts)
}

// after returns the orchestrator once its work has ended and is reported.
func after(t *testing.T, m *scripted, h *testkit.Hermes, do func(context.Context, *Orchestrator)) *fixture {
	t.Helper()
	h.Secret = reportSecret
	f := start(t, "http://127.0.0.1:1", "http://127.0.0.1:1")
	synctest.Test(t, func(t *testing.T) {
		client, err := a2aclient.NewFromEndpoints(t.Context(),
			[]*a2a.AgentInterface{a2a.NewAgentInterface("http://maintainer.test", a2a.TransportProtocolJSONRPC)},
			a2aclient.WithJSONRPCTransport(&http.Client{Transport: m}))
		if err != nil {
			t.Fatal(err)
		}
		f.o.Maintainer, f.o.Reports.Client = client, &http.Client{Transport: h}
		// The report outlives the request that started the work.
		ctx, cancel := context.WithCancel(t.Context())
		do(ctx, f.o)
		cancel()
		time.Sleep(lostAfter + 2*report.GiveUpAfter)
	})
	if len(f.model.Requests) != 0 {
		t.Error("a report asked the model")
	}
	return f
}

func check(ctx context.Context, o *Orchestrator) { o.Check(ctx) }

func one(t *testing.T, got []string, wants ...string) {
	t.Helper()
	if len(got) != 1 {
		t.Fatalf("%d reports: %q", len(got), got)
	}
	for _, want := range wants {
		expect(t, got[0], want)
	}
}

const filed = "Items filed: 1.\n- Update web from 1.0.0 to 1.2.0: https://github.com/me/lab/pull/7"

func TestEveryPieceOfWorkIsReportedOnce(t *testing.T) {
	m := func() *scripted {
		return &scripted{takes: 4 * time.Minute, ends: "TASK_STATE_COMPLETED", says: filed}
	}
	got, _ := reports(t, m(), &testkit.Hermes{}, check)
	// The clock of the test starts here.
	one(t, got, "Cluster maintainer: update check completed.\nStarted Sat 1 Jan 00:00 UTC, took 4m0s.\n\n"+filed)

	got, _ = reports(t, m(), &testkit.Hermes{}, func(ctx context.Context, o *Orchestrator) {
		if _, err := o.start(ctx, "update web"); err != nil {
			t.Error(err)
		}
	})
	one(t, got, "Cluster maintainer: update of web completed.")
}

func TestAFailedOrLostCheckIsReported(t *testing.T) {
	got, _ := reports(t, &scripted{takes: time.Minute, ends: "TASK_STATE_FAILED", says: "Nothing was filed."}, &testkit.Hermes{}, check)
	one(t, got, "update check failed.", "Nothing was filed.")
	got, _ = reports(t, &scripted{takes: time.Minute}, &testkit.Hermes{}, check)
	one(t, got, "update check lost.", "restarted or stopped answering")
	got, _ = reports(t, &scripted{takes: 100 * time.Hour}, &testkit.Hermes{}, check)
	one(t, got, "update check lost.")
}

func TestACheckThatDoesNotStartIsReported(t *testing.T) {
	got, _ := reports(t, &scripted{refuses: true}, &testkit.Hermes{}, check)
	one(t, got, "The scheduled update check of Sat 1 Jan 00:00 UTC did not start")
	if strings.Contains(got[0], "10.0.0.5") {
		t.Errorf("the report holds the error: %s", got[0])
	}
}

func TestARefusedReportIsSentAgainWithTheSameID(t *testing.T) {
	h := &testkit.Hermes{Outcomes: []string{testkit.Refused, testkit.Unreachable, testkit.Refused}}
	got, counts := reports(t, &scripted{ends: "TASK_STATE_COMPLETED", says: filed}, h, check)
	one(t, got, filed)
	expect(t, counts, `cluster_maintainer_reports_total{result="delivered"} 1`)
	if ids := h.IDs(); len(ids) != 3 || ids[0] != ids[1] || ids[1] != ids[2] {
		t.Errorf("the ids %q", ids)
	}
}

func TestALostAnswerGivesTheOperatorOneReport(t *testing.T) {
	deliveredOnce(t, testkit.LostAnswer)
}

func TestAGatewayErrorAfterDeliveryGivesOneReport(t *testing.T) {
	deliveredOnce(t, testkit.GatewayError)
}

func deliveredOnce(t *testing.T, outcome string) {
	t.Helper()
	h := &testkit.Hermes{Outcomes: []string{outcome}}
	got, counts := reports(t, &scripted{ends: "TASK_STATE_COMPLETED", says: filed}, h, check)
	one(t, got, filed)
	expect(t, counts, `cluster_maintainer_reports_total{result="delivered"} 1`)
	if h.Asked() != 2 {
		t.Errorf("Hermes was asked %d times", h.Asked())
	}
}

func TestAReportIsGivenUpAfterAnHour(t *testing.T) {
	h := &testkit.Hermes{Outcomes: slices.Repeat([]string{testkit.Refused}, 1000)}
	got, counts := reports(t, &scripted{ends: "TASK_STATE_COMPLETED"}, h, check)
	if asked := h.Asked(); len(got) != 0 || asked < 50 || asked > 61 {
		t.Errorf("%d tries, delivered %q", asked, got)
	}
	expect(t, counts, `cluster_maintainer_reports_total{result="lost"} 1`)
}

func TestTheMaintainersWorkIsCounted(t *testing.T) {
	for result, m := range map[string]*scripted{
		completed: {ends: "TASK_STATE_COMPLETED"},
		failed:    {ends: "TASK_STATE_FAILED"},
		lost:      {},
		missed:    {refuses: true},
	} {
		_, counts := reports(t, m, &testkit.Hermes{}, check)
		for _, other := range []string{completed, failed, lost, missed} {
			want := 0
			if other == result {
				want = 1
			}
			expect(t, counts, fmt.Sprintf(`cluster_maintainer_work_total{result=%q} %d`, other, want))
		}
	}
}
