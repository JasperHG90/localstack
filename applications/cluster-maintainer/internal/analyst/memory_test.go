//go:build grafeo

package analyst

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func TestTheAnalystsMemorySurvivesARestart(t *testing.T) {
	dir := t.TempDir()
	open := func() *memory.Memory {
		t.Helper()
		facts, err := memory.Open(dir)
		if err != nil {
			t.Fatal(err)
		}
		return facts
	}
	const fact = "Hermes searches a lot at night, which is normal."
	w := (&world{facts: open()}).start(t)
	w.model = script("Saved.", remembering(fact, "412 calls", "", "agent:hermes"))
	w.ask("one", "remember that the night is busy")
	if err := w.facts.Close(); err != nil {
		t.Fatal(err)
	}
	w.facts = open()
	defer w.facts.Close()
	w.restart(w.env)
	w.requests = nil
	w.model = script("Yes.", testkit.CallTool("recall", `{"query":"is the night normal?","about":"agent:hermes"}`))
	w.ask("one", "and now?")
	holds(t, "after the restart", w.requests[len(w.requests)-1], []string{fact, "remember that the night is busy"}, nil)
	if body, err := os.ReadFile(filepath.Join(dir, "facts.json")); err != nil || !strings.Contains(string(body), fact) {
		t.Errorf("the export: %v %s", err, body)
	}
}
