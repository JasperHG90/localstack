package diagnostician

import (
	"context"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func start(t *testing.T, modelURL string) *httptest.Server {
	return startWith(t, testMemory(t), map[string]string{"MODEL_URL": modelURL})
}

func startWith(t *testing.T, facts *memory.Memory, set map[string]string) *httptest.Server {
	t.Helper()
	given := map[string]string{
		"LISTEN_ADDR": "127.0.0.1:0", "PUBLIC_URL": "https://gateway.test/diagnose",
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers), "MODEL": "m", "EMBEDDING_MODEL": "e",
		"GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"), "PROXY_SOCKET": "/nonexistent", "MEMORY_DIR": t.TempDir(),
		"OPENOBSERVE_URL": "http://127.0.0.1:1", "OPENOBSERVE_LOGIN_FILE": testkit.TokenFile(t, "user:password"),
		"REPORT_URL": "http://127.0.0.1:1", "REPORT_SECRET_FILE": testkit.TokenFile(t, "report-secret"),
	}
	maps.Copy(given, set)
	env, err := settings.Load(func(name string) string { return given[name] }, Settings)
	if err != nil {
		t.Fatal(err)
	}
	handler, err := NewHandler(context.Background(), env, facts)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(handler)
	t.Cleanup(srv.Close)
	return srv
}

func TestDiagnosticianStartsWithItsOwnSettings(t *testing.T) {
	resp, err := http.Get(start(t, "http://127.0.0.1:1").URL + "/.well-known/agent-card.json")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if body, _ := io.ReadAll(resp.Body); resp.StatusCode != http.StatusOK || !strings.Contains(string(body), Name) {
		t.Errorf("%d %s", resp.StatusCode, body)
	}
}

// The maintainer's test of the same name holds the other half: there Hermes is refused.
func TestHermesMayOnlyAskForADiagnosis(t *testing.T) {
	model := testkit.NewFakeModel(t, func(string) string {
		return `{"role":"assistant","content":"Cause: all is well\nEvidence: none\nNext step: nothing"}`
	})
	code, body := testkit.RPC(t, start(t, model.URL+"/v1"), "hermes", "SendMessage", testkit.Question("is anything down?"))
	if code != http.StatusOK || !strings.Contains(body, "all is well") {
		t.Errorf("%d %s", code, body)
	}
}

func TestEveryGatewayCallNamesItsConversation(t *testing.T) {
	model := testkit.NewFakeModel(t, func(request string) string {
		if strings.Contains(request, `"role":"tool"`) {
			return `{"role":"assistant","content":"fine"}`
		}
		return testkit.CallTool("query_metrics", `{"query":"up"}`)
	})
	facts := testMemory(t)
	srv := startWith(t, facts, map[string]string{"MODEL_URL": model.URL + "/v1"})
	ask := func(caller, conversation string) []string {
		t.Helper()
		before := len(model.Sessions)
		question := strings.Replace(testkit.Question("hi"), "shared", conversation, 1)
		if _, body := testkit.RPC(t, srv, caller, "SendMessage", question); !strings.Contains(body, "TASK_STATE_COMPLETED") {
			t.Fatal(body)
		}
		return slices.Compact(slices.Clone(model.Sessions[before:]))
	}
	for _, c := range []struct{ caller, conversation, want string }{
		{"operator", "one", Name + "/operator/one"},
		{"operator", "one", Name + "/operator/one"},
		{"operator", "two", Name + "/operator/two"},
		{"hermes", "one", Name + "/hermes/one"},
		{"operator", `a\nb/é`, Name + "/operator/a%0Ab%2F%C3%A9"},
	} {
		if got := ask(c.caller, c.conversation); !slices.Equal(got, []string{c.want}) {
			t.Errorf("%s in %q: %q", c.caller, c.conversation, got)
		}
	}
	facts.Embed(api.WithSession(t.Context(), "talk"), []string{"a fact"})
	if got := model.Sessions[len(model.Sessions)-1]; got != "talk" {
		t.Errorf("the embedding call: %q", got)
	}
}
