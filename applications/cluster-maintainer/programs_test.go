// Tests of what the programs share and of how they start.
package clustermaintainer_test

import (
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/analyst"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/diagnostician"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/maintainer"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/orchestrator"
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

// A comma ends a description in a jsonschema tag, and the model never sees the rest.
func TestNoToolDescriptionIsCutShort(t *testing.T) {
	files, err := filepath.Glob("internal/*/*.go")
	if err != nil || len(files) == 0 {
		t.Fatal(files, err)
	}
	cut := regexp.MustCompile(`jsonschema:"[^"]*description=[^",]*,[^"]*"`)
	for _, file := range files {
		code, err := os.ReadFile(file)
		if err != nil {
			t.Fatal(err)
		}
		for _, tag := range cut.FindAllString(string(code), -1) {
			t.Errorf("%s: %s", file, tag)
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
	for _, name := range []string{"GITHUB_TOKEN_FILE", "MAINTAINER_TOKEN_FILE"} {
		env := append(complete(diagnostician.Settings), name+"=/run/x")
		if out := start(t, "diagnostician", env); !strings.Contains(out, name+" is set, and this program must not have it") {
			t.Errorf("started with %s: %s", name, out)
		}
	}
}

func TestMaintainerRefusesClusterSettings(t *testing.T) {
	for _, name := range []string{"OPENOBSERVE_LOGIN_FILE", "NOMAD_TOKEN_FILE", "MEMORY_DIR", "DIAGNOSTICIAN_TOKEN_FILE"} {
		env := append(complete(maintainer.Settings), name+"=/run/x")
		for _, args := range [][]string{nil, {"check"}} {
			if out := start(t, "maintainer", env, args...); !strings.Contains(out, name+" is set, and this program must not have it") {
				t.Errorf("maintainer %v started with %s: %s", args, name, out)
			}
		}
	}
}

func TestOrchestratorSharesNoAgentPackage(t *testing.T) {
	agents := []string{"diagnostician", "maintainer", "orchestrator"}
	for _, program := range agents {
		deps := dependencies(t, program)
		for _, agent := range agents {
			if held := slices.Contains(deps, module+"/internal/"+agent); held != (agent == program) {
				t.Errorf("%s holds the code of the %s: %v", program, agent, held)
			}
		}
	}
}

func TestOrchestratorRefusesTheOthersCredentials(t *testing.T) {
	for _, name := range []string{"GITHUB_TOKEN_FILE", "OPENOBSERVE_LOGIN_FILE", "NOMAD_TOKEN_FILE", "MEMORY_DIR"} {
		env := append(complete(orchestrator.Settings), "CHECK_AT=Mon 06:00", name+"=/run/x")
		if out := start(t, "orchestrator", env); !strings.Contains(out, name+" is set, and this program must not have it") {
			t.Errorf("started with %s: %s", name, out)
		}
	}
}

func TestOrchestratorRefusesABadCheckTime(t *testing.T) {
	for _, at := range []string{"", "Mon", "06:00", "Someday 06:00", "Mon 25:00", "Mon 06:00 extra"} {
		env := append(complete(orchestrator.Settings), "CHECK_AT="+at)
		if out := start(t, "orchestrator", env); !strings.Contains(out, "CHECK_AT") {
			t.Errorf("CHECK_AT=%q: %s", at, out)
		}
	}
}

func TestAnalystSharesNoAgentPackage(t *testing.T) {
	agents := []string{"analyst", "diagnostician", "maintainer", "orchestrator"}
	for _, program := range agents {
		deps := dependencies(t, program)
		for _, agent := range agents {
			if held := slices.Contains(deps, module+"/internal/"+agent); held != (agent == program) {
				t.Errorf("%s holds the code of the %s: %v", program, agent, held)
			}
		}
		remembers := slices.ContainsFunc(deps, func(dep string) bool { return strings.Contains(dep, "grafeo") })
		if want := program == "analyst" || program == "diagnostician"; remembers != want {
			t.Errorf("%s holds the memory library: %v", program, remembers)
		}
	}
}

func TestAnalystRefusesWhatIsNotItsOwn(t *testing.T) {
	for _, name := range []string{"GITHUB_TOKEN_FILE", "GITHUB_REPO", "NOMAD_TOKEN_FILE", "DIAGNOSTICIAN_TOKEN_FILE", "MAINTAINER_TOKEN_FILE"} {
		env := append(complete(analyst.Settings), "REPORT_AT=05:00", name+"=/run/x")
		if out := start(t, "analyst", env); !strings.Contains(out, name+" is set, and this program must not have it") {
			t.Errorf("started with %s: %s", name, out)
		}
	}
}

func TestAnalystRefusesABadReportTime(t *testing.T) {
	for _, at := range []string{"25:00", "Mon 06:00"} {
		env := append(complete(analyst.Settings), "REPORT_AT="+at)
		if out := start(t, "analyst", env); !strings.Contains(out, "REPORT_AT") {
			t.Errorf("REPORT_AT=%q: %s", at, out)
		}
	}
}

func TestAnalystStartsWithoutAReportTime(t *testing.T) {
	out := start(t, "analyst", append(complete(analyst.Settings), "REPORT_AT="))
	if strings.Contains(out, "REPORT_AT") || !strings.Contains(out, "listen") {
		t.Errorf("did not get past its settings: %s", out)
	}
}
