//go:build grafeo

package memory

import (
	"context"
	"os"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox"
)

func TestMemoryInsideTheImage(t *testing.T) {
	if os.Getenv("SANDBOX_ATTACK") != "memory" {
		t.Skip("runs only inside the image, with just test-sandbox")
	}
	if err := sandbox.Apply(nil, "/data"); err != nil {
		t.Fatal(err)
	}
	m := openTest(t, "/data")
	usage, err := m.graph.(grafeoGraph).db.MemoryUsage()
	if err != nil || usage.LimitBytes != memoryLimit {
		t.Errorf("the memory limit is %+v, want %d: %v", usage, memoryLimit, err)
	}
	task, _ := Begin(context.Background(), "operator/1")
	if _, err := m.Remember(task, Note{Text: "registry fails when the disk is full", Evidence: "a log line at 10:00", About: []string{"job:registry"}}); err != nil {
		t.Fatal(err)
	}
	if err := m.Close(); err != nil {
		t.Fatal(err)
	}
	found, err := openTest(t, "/data").Recall(context.Background(), Query{Query: "disk"})
	if facts, _ := found.([]Fact); err != nil || len(facts) != 1 {
		t.Errorf("after the reopen: %v %v", found, err)
	}
}
