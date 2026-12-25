// Tests of what the two programs share and of how they start.
package clustermaintainer_test

import (
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/diagnostician"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/maintainer"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

const module = "github.com/JasperHG90/localstack/applications/cluster-maintainer"

func dependencies(t *testing.T, program string) []string {
	t.Helper()
	out, err := exec.Command("go", "list", "-buildvcs=false", "-deps", "-tags", "grafeo", "./cmd/"+program).Output()
	if err != nil {
		t.Fatal(err)
	}
	return strings.Fields(string(out))
}

func TestProgramsDoNotShareAgentPackages(t *testing.T) {
	for program, other := range map[string]string{"diagnostician": "maintainer", "maintainer": "diagnostician"} {
		deps := dependencies(t, program)
		if !slices.Contains(deps, module+"/internal/"+program) {
			t.Errorf("%s does not hold its own agent, so this test looks at the wrong thing", program)
		}
		if slices.Contains(deps, module+"/internal/"+other) {
			t.Errorf("%s holds the code of the %s", program, other)
		}
	}
	for _, dep := range dependencies(t, "maintainer") {
		if strings.Contains(dep, "grafeo") {
			t.Errorf("the maintainer holds the memory library: %s", dep)
		}
	}
}

// start runs a program that must stop by itself, and returns what it logged.
func start(t *testing.T, program string, env []string, args ...string) string {
	t.Helper()
	binary := filepath.Join(t.TempDir(), program)
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, "./cmd/"+program).CombinedOutput(); err != nil {
		t.Fatalf("%v %s", err, out)
	}
	cmd := exec.CommandContext(t.Context(), binary, args...)
	cmd.Env = env
	out, err := cmd.CombinedOutput()
	if err == nil {
		t.Errorf("%s %v exited without an error", program, args)
	}
	return string(out)
}

func complete(names settings.Names) []string {
	var env []string
	for _, name := range names.Required {
		env = append(env, name+"=/nonexistent")
	}
	return env
}

func TestDiagnosticianRefusesAGitHubToken(t *testing.T) {
	env := append(complete(diagnostician.Settings), "GITHUB_TOKEN_FILE=/run/github")
	if out := start(t, "diagnostician", env); !strings.Contains(out, "GITHUB_TOKEN_FILE is set, and this program must not have it") {
		t.Errorf("started with a GitHub token: %s", out)
	}
}

func TestMaintainerRefusesClusterSettings(t *testing.T) {
	for _, name := range []string{"OPENOBSERVE_LOGIN_FILE", "NOMAD_TOKEN_FILE", "MEMORY_DIR"} {
		env := append(complete(maintainer.Settings), name+"=/run/x")
		for _, args := range [][]string{nil, {"check"}} {
			if out := start(t, "maintainer", env, args...); !strings.Contains(out, name+" is set, and this program must not have it") {
				t.Errorf("maintainer %v started with %s: %s", args, name, out)
			}
		}
	}
}
