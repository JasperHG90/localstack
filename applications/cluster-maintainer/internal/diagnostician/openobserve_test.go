package diagnostician

import (
	"bytes"
	"context"
	"fmt"
	"net/http"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

// TestRealOpenObserve runs the tools against a throwaway OpenObserve, which it fills
// with lines in the shape Alloy ships. Set OPENOBSERVE_TEST_URL and
// OPENOBSERVE_TEST_LOGIN (user:password) to run it.
func TestRealOpenObserve(t *testing.T) {
	base, login := os.Getenv("OPENOBSERVE_TEST_URL"), os.Getenv("OPENOBSERVE_TEST_LOGIN")
	if base == "" {
		t.Skip("OPENOBSERVE_TEST_URL is not set")
	}
	ctx := context.Background()
	o2 := api.New(base+"/api/default", api.TokenClient("Authorization", "Basic ", testkit.TokenFile(t, login), 30*time.Second))
	c := &Cluster{OpenObserve: o2}
	now := time.Now()
	send := func(path, body string) {
		t.Helper()
		req, _ := http.NewRequest("POST", o2.URL+path, bytes.NewBufferString(body))
		req.Header.Set("Content-Type", "application/json")
		if answer, err := o2.Do(req, http.StatusOK); err != nil || strings.Contains(string(answer), `"failed":1`) {
			t.Fatalf("%s: %v %s", path, err, answer)
		}
	}
	at := now.Add(-time.Minute).UnixMicro()
	send("/nomad/_json", fmt.Sprintf(`[{"_timestamp":%d,"host":"radxa","nomad_job":"web","task":"web","alloc_id":"%s","stream":"stderr","body":"FATAL: it's the disk, 100%% full"},{"_timestamp":%d,"host":"radxa","nomad_job":"db","task":"db","alloc_id":"b","stream":"stdout","body":"ready"}]`, at, alloc, at))
	send("/journal/_json", fmt.Sprintf(`[{"_timestamp":%d,"host":"radxa","unit":"nomad.service","level":"info","body":"client.alloc_runner.task_runner: Task event: alloc_id=%s task=web type=Terminated msg=\"Exit Code: 137, OOM Killed\" failed=false"}]`, at, alloc))
	send("/ingest/metrics/_json", fmt.Sprintf(`[{"__name__":"up","__type__":"gauge","job":"node","instance":"radxa","_timestamp":%d,"value":1},{"__name__":"up","__type__":"gauge","job":"node","instance":"quiet","_timestamp":%d,"value":1}]`, now.Unix(), now.Unix()))

	eventually := func(want string, ask func() (any, error)) {
		t.Helper()
		var got string
		for range 30 {
			out, err := ask()
			if err != nil {
				got = err.Error()
			} else if got = testkit.Text(t, out, nil); strings.Contains(got, want) {
				return
			}
			time.Sleep(time.Second)
		}
		t.Errorf("%q is missing from %s", want, got)
	}
	logs := func(in logsInput) func() (any, error) { return func() (any, error) { return c.searchLogs(ctx, in) } }
	eventually("100% full", logs(logsInput{Stream: "nomad", NomadJob: "web", Task: "web", Host: "radxa", AllocID: alloc, Contains: "IT'S THE DISK"}))
	eventually("OOM Killed", logs(logsInput{Stream: "journal", Unit: "nomad.service", Contains: alloc}))
	eventually(`"nomad_job":"db"`, logs(logsInput{Stream: "nomad", CountBy: "nomad_job"}))
	eventually("no lines match", logs(logsInput{Stream: "nomad", Contains: "x') OR 1=1 --"}))
	eventually("no lines match", logs(logsInput{Stream: "nomad", EndedAgo: 30}))
	eventually(`"instance":"radxa"`, func() (any, error) { return c.queryMetrics(ctx, metricsInput{Query: `up{job="node"}`}) })
	eventually(`"instance":"radxa"`, func() (any, error) {
		return c.queryMetrics(ctx, metricsInput{Query: `up{job="node"}`, Minutes: 10})
	})
	eventually("no series match", func() (any, error) { return c.queryMetrics(ctx, metricsInput{Query: `up == 0`}) })
	for name, want := range map[string]bool{"job:web": true, "job:node": true, "job:typo": false, "node:radxa": true, "node:quiet": true, `node:x"} or up{job="node`: false} {
		kind, bare, _ := strings.Cut(name, ":")
		if err := c.Known(ctx, kind, bare); (err == nil) != want || (err != nil && !strings.Contains(err.Error(), "logs of the last three days, the metric up")) {
			t.Errorf("%s known: %v", name, err)
		}
	}
	out, err := c.queryMetrics(ctx, metricsInput{Query: "not_a_metric"})
	t.Logf("unknown metric: %v %v", out, err)
}
