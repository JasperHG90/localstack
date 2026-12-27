package maintainer

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func start(t *testing.T) *httptest.Server {
	t.Helper()
	given := map[string]string{
		"LISTEN_ADDR": "127.0.0.1:0", "PUBLIC_URL": "https://gateway.test/maintain",
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers), "MODEL_URL": "http://127.0.0.1:1", "MODEL": "m",
		"GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"), "PROXY_SOCKET": "/nonexistent",
		"GITHUB_REPO": "me/lab", "GITHUB_TOKEN_FILE": testkit.TokenFile(t, "github-token"),
	}
	env, err := settings.Load(func(name string) string { return given[name] }, Settings)
	if err != nil {
		t.Fatal(err)
	}
	handler, err := NewHandler(context.Background(), env)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(handler)
	t.Cleanup(srv.Close)
	return srv
}

func TestMaintainerStartsWithItsOwnSettings(t *testing.T) {
	resp, err := http.Get(start(t).URL + "/.well-known/agent-card.json")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if body, _ := io.ReadAll(resp.Body); resp.StatusCode != http.StatusOK || !strings.Contains(string(body), Name) {
		t.Errorf("%d %s", resp.StatusCode, body)
	}
}

// The diagnostician's test of the same name holds the other half: there Hermes is answered.
func TestHermesMayOnlyAskForADiagnosis(t *testing.T) {
	// ListTasks needs neither GitHub nor a model, so only the caller decides the answer.
	srv := start(t)
	if code, body := testkit.RPC(t, srv, "operator", "ListTasks", `{}`); code != http.StatusOK {
		t.Fatalf("the operator got %d %s", code, body)
	}
	for method, params := range map[string]string{"ListTasks": `{}`, "SendMessage": testkit.Question("file this log line")} {
		if code, body := testkit.RPC(t, srv, "hermes", method, params); code != http.StatusForbidden {
			t.Errorf("hermes got %d on %s: %s", code, method, body)
		}
	}
}

func TestMaintainerHasNoHermesSetting(t *testing.T) {
	for _, name := range slices.Concat(Settings.Required, Settings.Optional, CheckSettings.Required, CheckSettings.Optional) {
		if strings.Contains(name, "HERMES") {
			t.Errorf("the maintainer reads %s", name)
		}
	}
	if strings.Contains(strings.ToLower(instruction), "hermes") {
		t.Error("the prompt mentions Hermes")
	}
}

func TestAnotherGitHubAddressNeedsADryRun(t *testing.T) {
	for _, name := range []string{"GITHUB_API_URL", "GITHUB_ARCHIVE_URL"} {
		env := map[string]string{"GITHUB_REPO": "me/lab", name: "http://fakes:8000"}
		if _, err := repo(env); err == nil {
			t.Errorf("%s was accepted without DRY_RUN", name)
		}
		env["DRY_RUN"] = "1"
		if r, err := repo(env); err != nil || r.DryRun == nil {
			t.Errorf("%s with DRY_RUN gave %+v, %v", name, r, err)
		}
	}
	if r, err := repo(map[string]string{}); err != nil || r.DryRun != nil || r.API.URL != githubAPI || r.Archives != githubArchives {
		t.Errorf("no address gave %+v, %v", r, err)
	}
}

func TestTheScheduledCheckNamesItsSession(t *testing.T) {
	model := testkit.NewFakeModel(t, func(string) string { return `{"role":"assistant","content":"fine"}` })
	m, _, _ := newMaintainer(t)
	_, err := Check(t.Context(), map[string]string{
		"MODEL_URL": model.URL + "/v1", "MODEL": "m", "GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"),
		"GITHUB_REPO": "me/lab", "GITHUB_TOKEN_FILE": testkit.TokenFile(t, "github-token"),
		"GITHUB_API_URL": m.Repo.API.URL, "GITHUB_ARCHIVE_URL": m.Repo.Archives, "DRY_RUN": "1",
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(model.Sessions) != 1 || !strings.HasPrefix(model.Sessions[0], Name+"/check/") {
		t.Errorf("sessions %q", model.Sessions)
	}
}
