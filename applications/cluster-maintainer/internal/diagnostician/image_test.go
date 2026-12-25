//go:build grafeo

package diagnostician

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
	task := context.WithValue(context.Background(), taskKey{}, &memoryTask{session: "operator/1"})
	if _, err := m.remember(task, rememberInput{Text: "registry fails when the disk is full", Evidence: "a log line at 10:00", About: []string{"job:registry"}}); err != nil {
		t.Fatal(err)
	}
	if err := m.graph.close(); err != nil {
		t.Fatal(err)
	}
	found, err := openTest(t, "/data").recall(context.Background(), recallInput{Query: "disk"})
	if facts, _ := found.([]Fact); err != nil || len(facts) != 1 {
		t.Errorf("after the reopen: %v %v", found, err)
	}
}
