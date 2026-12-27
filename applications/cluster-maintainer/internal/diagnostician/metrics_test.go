package diagnostician

import (
	"io"
	"net/http"
	"regexp"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func TestMetricsCountTasksAndShowNoText(t *testing.T) {
	model := testkit.NewFakeModel(t, func(request string) string {
		if strings.Contains(request, "break") {
			return "not JSON"
		}
		return `{"role":"assistant","content":"Cause: secret-answer\nEvidence: none\nNext step: nothing"}`
	})
	srv := start(t, model.URL+"/v1")
	read := func() string {
		resp, err := http.Get(srv.URL + "/metrics")
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		body, _ := io.ReadAll(resp.Body)
		return string(body)
	}
	holds := func(body, line string) {
		t.Helper()
		if !strings.Contains(body, line+"\n") {
			t.Errorf("no %q in\n%s", line, body)
		}
	}
	holds(read(), `cluster_maintainer_tasks_total{caller="hermes",result="failed"} 0`)

	testkit.RPC(t, srv, "hermes", "SendMessage", testkit.Question("secret-question"))
	testkit.RPC(t, srv, "hermes", "SendMessage", testkit.Question("break"))
	testkit.RPC(t, srv, "nobody", "SendMessage", testkit.Question("secret-question"))

	body := read()
	holds(body, `cluster_maintainer_tasks_total{caller="hermes",result="completed"} 1`)
	holds(body, `cluster_maintainer_tasks_total{caller="hermes",result="failed"} 1`)
	holds(body, `cluster_maintainer_tasks_total{caller="operator",result="completed"} 0`)
	if !regexp.MustCompile(`(?m)^cluster_maintainer_task_seconds_total\{caller="hermes"\} \d*\.?\d+(e-\d+)?$`).MatchString(body) ||
		strings.Contains(body, `seconds_total{caller="hermes"} 0`+"\n") {
		t.Errorf("no duration in\n%s", body)
	}
	for _, private := range []string{"secret", "nobody", "token"} {
		if strings.Contains(body, private) {
			t.Errorf("%q in\n%s", private, body)
		}
	}
}
