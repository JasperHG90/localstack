package orchestrator

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/report"
)

const reportSecret = "a-secret-that-only-hermes-shares"

// hermes is its webhook. It remembers an id before it delivers, also when the
// delivery then fails (spike:maintainer-reports-to-hermes/1).
type hermes struct {
	outcomes []string // of the first requests: "refuse", "lose the answer" or "unreachable"

	mu        sync.Mutex
	asked     int
	ids       map[string]bool
	delivered []string
}

func (h *hermes) RoundTrip(r *http.Request) (*http.Response, error) {
	h.mu.Lock()
	defer h.mu.Unlock()
	reply := func(code int, status string) (*http.Response, error) {
		return &http.Response{StatusCode: code, Header: http.Header{}, Body: io.NopCloser(strings.NewReader(`{"status":"` + status + `"}`))}, nil
	}
	outcome := ""
	if h.asked < len(h.outcomes) {
		outcome = h.outcomes[h.asked]
	}
	h.asked++
	if outcome == "unreachable" {
		return nil, errors.New("connection refused")
	}
	body, _ := io.ReadAll(r.Body)
	sum := hmac.New(sha256.New, []byte(reportSecret))
	sum.Write([]byte(r.Header.Get("X-Webhook-Timestamp") + "." + string(body)))
	if r.Method != http.MethodPost || r.Header.Get("X-Webhook-Signature-V2") != hex.EncodeToString(sum.Sum(nil)) {
		return reply(http.StatusNotFound, "error")
	}
	id := r.Header.Get("webhook-id")
	if h.ids[id] {
		return reply(http.StatusOK, "duplicate")
	}
	if h.ids == nil {
		h.ids = map[string]bool{}
	}
	h.ids[id] = true
	if outcome == "refuse" {
		return reply(http.StatusBadGateway, "error")
	}
	var report struct{ Text string }
	if err := json.Unmarshal(body, &report); err != nil {
		return nil, err
	}
	h.delivered = append(h.delivered, report.Text)
	if outcome == "lose the answer" {
		return nil, errors.New("connection reset")
	}
	return reply(http.StatusOK, "delivered")
}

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
func reports(t *testing.T, m *scripted, h *hermes, do func(context.Context, *Orchestrator)) ([]string, string) {
	t.Helper()
	f := after(t, m, h, do)
	resp, err := http.Get(f.srv.URL + "/metrics")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	counts, _ := io.ReadAll(resp.Body)
	return h.delivered, string(counts)
}

// after returns the orchestrator once its work has ended and is reported.
func after(t *testing.T, m *scripted, h *hermes, do func(context.Context, *Orchestrator)) *fixture {
	t.Helper()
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
	got, _ := reports(t, m(), &hermes{}, check)
	// The clock of the test starts here.
	one(t, got, "Cluster maintainer: update check completed.\nStarted Sat 1 Jan 00:00 UTC, took 4m0s.\n\n"+filed)

	got, _ = reports(t, m(), &hermes{}, func(ctx context.Context, o *Orchestrator) {
		if _, err := o.start(ctx, "update web"); err != nil {
			t.Error(err)
		}
	})
	one(t, got, "Cluster maintainer: update of web completed.")
}

func TestAFailedOrLostCheckIsReported(t *testing.T) {
	got, _ := reports(t, &scripted{takes: time.Minute, ends: "TASK_STATE_FAILED", says: "Nothing was filed."}, &hermes{}, check)
	one(t, got, "update check failed.", "Nothing was filed.")
	got, _ = reports(t, &scripted{takes: time.Minute}, &hermes{}, check)
	one(t, got, "update check lost.", "restarted or stopped answering")
	got, _ = reports(t, &scripted{takes: 100 * time.Hour}, &hermes{}, check)
	one(t, got, "update check lost.")
}

func TestACheckThatDoesNotStartIsReported(t *testing.T) {
	got, _ := reports(t, &scripted{refuses: true}, &hermes{}, check)
	one(t, got, "The scheduled update check of Sat 1 Jan 00:00 UTC did not start")
	if strings.Contains(got[0], "10.0.0.5") {
		t.Errorf("the report holds the error: %s", got[0])
	}
}

func TestARefusedReportIsSentAgain(t *testing.T) {
	got, counts := reports(t, &scripted{ends: "TASK_STATE_COMPLETED", says: filed}, &hermes{outcomes: []string{"refuse", "unreachable", "refuse"}}, check)
	one(t, got, filed)
	expect(t, counts, `cluster_maintainer_reports_total{result="delivered"} 1`)
}

func TestAReportWithoutAnAnswerIsNotDeliveredTwice(t *testing.T) {
	h := &hermes{outcomes: []string{"lose the answer"}}
	got, _ := reports(t, &scripted{ends: "TASK_STATE_COMPLETED", says: filed}, h, check)
	one(t, got, filed)
	if h.asked != 2 {
		t.Errorf("Hermes was asked %d times", h.asked)
	}
}

func TestAReportIsGivenUpAfterAnHour(t *testing.T) {
	always := make([]string, 1000)
	for i := range always {
		always[i] = "refuse"
	}
	h := &hermes{outcomes: always}
	got, counts := reports(t, &scripted{ends: "TASK_STATE_COMPLETED"}, h, check)
	if len(got) != 0 || h.asked < 50 || h.asked > 61 {
		t.Errorf("%d tries, delivered %q", h.asked, got)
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
		_, counts := reports(t, m, &hermes{}, check)
		for _, other := range []string{completed, failed, lost, missed} {
			want := 0
			if other == result {
				want = 1
			}
			expect(t, counts, fmt.Sprintf(`cluster_maintainer_work_total{result=%q} %d`, other, want))
		}
	}
}
