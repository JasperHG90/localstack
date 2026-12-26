package diagnostician

import (
	"context"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func start(t *testing.T, modelURL string) *httptest.Server {
	return startWith(t, testMemory(t), map[string]string{"MODEL_URL": modelURL})
}

func startWith(t *testing.T, memory *Memory, set map[string]string) *httptest.Server {
	t.Helper()
	given := map[string]string{
		"LISTEN_ADDR": "127.0.0.1:0", "PUBLIC_URL": "https://gateway.test/diagnose",
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers), "MODEL": "m", "EMBEDDING_MODEL": "e",
		"GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"), "PROXY_SOCKET": "/nonexistent", "MEMORY_DIR": t.TempDir(),
		"OPENOBSERVE_URL": "http://127.0.0.1:1", "OPENOBSERVE_LOGIN_FILE": testkit.TokenFile(t, "user:password"),
	}
	maps.Copy(given, set)
	env, err := settings.Load(func(name string) string { return given[name] }, Settings)
	if err != nil {
		t.Fatal(err)
	}
	handler, err := NewHandler(context.Background(), env, memory)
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
