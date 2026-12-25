package server

import (
	"context"
	"iter"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
)

type slow struct{}

func (slow) Execute(ctx context.Context, call *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(yield func(a2a.Event, error) bool) {
		if !yield(a2a.NewSubmittedTask(call, call.Message), nil) {
			return
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(3 * time.Second):
		}
		if yield(a2a.NewArtifactEvent(call, a2a.NewTextPart("late answer")), nil) {
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateCompleted, nil), nil)
		}
	}
}

func (slow) Cancel(context.Context, *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(func(a2a.Event, error) bool) {}
}

func TestLater(t *testing.T) {
	srv := httptest.NewServer(a2asrv.NewJSONRPCHandler(a2asrv.NewHandler(slow{})))
	defer srv.Close()
	client, err := a2aclient.NewFromEndpoints(t.Context(), []*a2a.AgentInterface{a2a.NewAgentInterface(srv.URL, a2a.TransportProtocolJSONRPC)})
	if err != nil {
		t.Fatal(err)
	}
	start := time.Now()
	ctx, cancel := context.WithCancel(t.Context())
	sent, err := client.SendMessage(ctx, &a2a.SendMessageRequest{
		Message: a2a.NewMessage(a2a.MessageRoleUser, a2a.NewTextPart("go")),
		Config:  &a2a.SendMessageConfig{ReturnImmediately: true},
	})
	cancel()
	if err != nil {
		t.Fatal(err)
	}
	task := sent.(*a2a.Task)
	t.Logf("returned after %s in state %s", time.Since(start), task.Status.State)
	if time.Since(start) > time.Second {
		t.Fatal("the call waited for the answer")
	}
	for range 12 {
		time.Sleep(500 * time.Millisecond)
		got, err := client.GetTask(t.Context(), &a2a.GetTaskRequest{ID: task.ID})
		if err != nil {
			t.Fatal(err)
		}
		if got.Status.State.Terminal() {
			t.Logf("after %s: %s with %q", time.Since(start), got.Status.State, got.Artifacts[0].Parts[0].Text())
			return
		}
	}
	t.Fatal("the task never ended")
}
