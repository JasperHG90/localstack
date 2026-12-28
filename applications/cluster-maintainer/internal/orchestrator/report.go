package orchestrator

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

const (
	reportTime = "Mon 2 Jan 15:04 UTC"
	watchEvery = 30 * time.Second
	// lostAfter is above the maintainer's own limit of 45 minutes.
	lostAfter   = time.Hour
	retryEvery  = time.Minute
	giveUpAfter = time.Hour
)

// The ways the maintainer's work ends, which are the values of the label result.
const (
	completed = "completed"
	failed    = "failed"
	lost      = "lost"
	missed    = "missed"
)

// watch waits for the end of j and reports it.
func (o *Orchestrator) watch(ctx context.Context, j *job) {
	work := j.name()
	started := j.started.UTC().Format(reportTime)
	for time.Since(j.started) < lostAfter {
		time.Sleep(watchEvery)
		task, err := o.Maintainer.GetTask(ctx, &a2a.GetTaskRequest{ID: j.id})
		if errors.Is(err, a2a.ErrTaskNotFound) {
			break
		}
		if err != nil || !task.Status.State.Terminal() {
			continue
		}
		result := failed
		if task.Status.State == a2a.TaskStateCompleted {
			result = completed
		}
		o.end(ctx, j, result, fmt.Sprintf("Cluster maintainer: %s %s.\nStarted %s, took %s.\n\n%s",
			work, result, started, time.Since(j.started).Round(time.Minute/2), text(task)))
		return
	}
	o.end(ctx, j, lost, fmt.Sprintf("Cluster maintainer: %s lost.\nStarted %s. The maintainer restarted or stopped answering, so what it filed is not known.", work, started))
}

// end keeps the report for whoever asks, and sends it to the operator.
func (o *Orchestrator) end(ctx context.Context, j *job, result, report string) {
	o.mu.Lock()
	j.ended, o.report = true, report
	o.mu.Unlock()
	o.Reports.send(ctx, result, report)
}

// Reporter tells Hermes what became of the maintainer's work, and counts it. Hermes
// puts the text in the operator's chat as if the operator had said it. So the text
// holds no word of a model and no text of an error.
type Reporter struct {
	URL, SecretFile string
	Client          *http.Client

	mu            sync.Mutex
	work, reports map[string]int
}

func newReporter(url, secretFile string) *Reporter {
	return &Reporter{
		URL: url, SecretFile: secretFile,
		// Hermes may take minutes over a Telegram that fails. Giving up on it earlier would
		// turn that failure into a "duplicate".
		Client: api.TokenClient("", "", "", 280*time.Second),
		work:   map[string]int{}, reports: map[string]int{},
	}
}

func (r *Reporter) count(counts map[string]int, result string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	counts[result]++
}

// send counts the work and delivers its report, or gives up after an hour.
func (r *Reporter) send(ctx context.Context, result, report string) {
	slog.Info("maintainer's work ended", "result", result)
	r.count(r.work, result)
	// Hermes remembers an id for an hour, also when the delivery failed, and answers a
	// repeat with 200. So a refused report needs a new id. One without an answer may
	// have arrived, and keeps its id.
	id := rand.Text()
	for first := time.Now(); time.Since(first) < giveUpAfter; time.Sleep(retryEvery) {
		status, answer, err := r.post(ctx, id, report)
		if err != nil {
			slog.Warn("report not answered", "error", err)
			continue
		}
		if status == http.StatusOK {
			slog.Info("report delivered", "status", answer)
			r.count(r.reports, "delivered")
			return
		}
		slog.Warn("report refused", "code", status)
		id = rand.Text()
	}
	slog.Error("report given up")
	r.count(r.reports, lost)
}

// post returns the code, and Hermes's word for what it did, such as "duplicate".
func (r *Reporter) post(ctx context.Context, id, report string) (int, string, error) {
	secret, err := os.ReadFile(r.SecretFile)
	if err != nil {
		return 0, "", err
	}
	body, err := json.Marshal(map[string]string{"text": report})
	if err != nil {
		return 0, "", err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, r.URL, bytes.NewReader(body))
	if err != nil {
		return 0, "", err
	}
	now := strconv.FormatInt(time.Now().Unix(), 10)
	sum := hmac.New(sha256.New, bytes.TrimSpace(secret))
	fmt.Fprintf(sum, "%s.%s", now, body)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("webhook-id", id)
	req.Header.Set("X-Webhook-Timestamp", now)
	req.Header.Set("X-Webhook-Signature-V2", hex.EncodeToString(sum.Sum(nil)))
	resp, err := r.Client.Do(req)
	if err != nil {
		return 0, "", err
	}
	defer resp.Body.Close()
	var answer struct{ Status string }
	// Only the log needs the body.
	_ = json.NewDecoder(io.LimitReader(resp.Body, 1<<16)).Decode(&answer)
	return resp.StatusCode, answer.Status, nil
}

// metrics starts every count at zero, because Prometheus sees no increase in a count
// that first shows up as one.
func (r *Reporter) metrics(w io.Writer) {
	r.mu.Lock()
	defer r.mu.Unlock()
	fmt.Fprint(w, "# HELP cluster_maintainer_work_total The maintainer's work that ended or did not start.\n# TYPE cluster_maintainer_work_total counter\n")
	for _, result := range []string{completed, failed, lost, missed} {
		fmt.Fprintf(w, "cluster_maintainer_work_total{result=%q} %d\n", result, r.work[result])
	}
	fmt.Fprint(w, "# HELP cluster_maintainer_reports_total Reports on that work for the operator.\n# TYPE cluster_maintainer_reports_total counter\n")
	for _, result := range []string{"delivered", lost} {
		fmt.Fprintf(w, "cluster_maintainer_reports_total{result=%q} %d\n", result, r.reports[result])
	}
}
