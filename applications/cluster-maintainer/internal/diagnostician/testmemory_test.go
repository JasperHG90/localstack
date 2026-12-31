//go:build grafeo

package diagnostician

import (
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func testMemory(t *testing.T) *memory.Memory { return openTest(t, t.TempDir()) }

func openTest(t *testing.T, dir string) *memory.Memory {
	t.Helper()
	facts, err := memory.Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { facts.Close() })
	return facts
}

func TestAConversationSurvivesARestart(t *testing.T) {
	dir := t.TempDir()
	model := testkit.NewFakeModel(t, func(string) string { return `{"role":"assistant","content":"fine"}` })
	m := openTest(t, dir)
	testkit.RPC(t, serveWith(t, model, newFakeCluster(t), m), "hermes", "SendMessage", testkit.Question("it's about openviking"))
	m.Close()
	testkit.RPC(t, serveWith(t, model, newFakeCluster(t), openTest(t, dir)), "hermes", "SendMessage", testkit.Question("and now?"))
	if last := model.Requests[len(model.Requests)-1]; !strings.Contains(last, "it's about openviking") {
		t.Error("the conversation was lost")
	}
}
