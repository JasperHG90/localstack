package main

import (
	"context"
	"crypto/sha256"
	"fmt"
	"iter"
	"log/slog"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
	"github.com/a2aproject/a2a-go/v2/a2asrv/taskstore"
	"github.com/cloudwego/eino/schema"
)

const (
	runTimeout = 8 * time.Minute // under the edge's 600 seconds
	maxHistory = 20              // messages kept per conversation
	maxRequest = 1 << 20
)

// Callers maps the hash of each caller's token to its name.
type Callers map[[sha256.Size]byte]string

// LoadCallers reads one `name:token` per line.
func LoadCallers(path string) (Callers, error) {
	body, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	callers := Callers{}
	for _, line := range strings.Fields(string(body)) {
		name, token, ok := strings.Cut(line, ":")
		if !ok || name == "" || len(token) < 16 {
			return nil, fmt.Errorf("%s: each line must be name:token, with a token of 16 characters or more", path)
		}
		callers[sha256.Sum256([]byte(token))] = name
	}
	if len(callers) == 0 {
		return nil, fmt.Errorf("%s names no caller", path)
	}
	return callers, nil
}

type callerKey struct{}

// identify hands the caller's name to the A2A library, whose task store shows a
// caller only its own tasks.
type identify struct {
	a2asrv.PassthroughCallInterceptor
}

func (identify) Before(ctx context.Context, call *a2asrv.CallContext, _ *a2asrv.Request) (context.Context, any, error) {
	name, _ := ctx.Value(callerKey{}).(string)
	call.User = a2asrv.NewAuthenticatedUser(name, nil)
	return ctx, nil, nil
}

func taskOwner(ctx context.Context) (string, error) {
	if call, ok := a2asrv.CallContextFrom(ctx); ok && call.User != nil && call.User.Name != "" {
		return call.User.Name, nil
	}
	return "", a2a.ErrUnauthenticated
}

func newCard(name, description, publicURL string, skill a2a.AgentSkill) *a2a.AgentCard {
	return &a2a.AgentCard{
		Name: name, Description: description, Version: "0.1.0",
		SupportedInterfaces: []*a2a.AgentInterface{a2a.NewAgentInterface(publicURL, a2a.TransportProtocolJSONRPC)},
		DefaultInputModes:   []string{"text/plain"},
		DefaultOutputModes:  []string{"text/plain"},
		Capabilities:        a2a.AgentCapabilities{Streaming: true},
		Skills:              []a2a.AgentSkill{skill},
	}
}

func diagnoseCard(publicURL string) *a2a.AgentCard {
	return newCard("cluster-agent", "Diagnoses problems on the homelab cluster from the logs and metrics in OpenObserve. Changes nothing.", publicURL, a2a.AgentSkill{
		ID: "diagnose", Name: "Diagnose the cluster", Tags: []string{"logs", "metrics", "nomad", "health"},
		Description: "Finds out why a job, node or service is unhealthy, and shows the evidence.",
		Examples:    []string{"Is anything unhealthy right now?", "Why does openviking keep restarting?"},
	})
}

func maintainerCard(publicURL string) *a2a.AgentCard {
	return newCard("localstack-maintainer", "Maintains the public localstack repository: updates, release notes, issues and small pull requests. Cannot see the cluster.", publicURL, a2a.AgentSkill{
		ID: "maintain", Name: "Maintain the localstack repository", Tags: []string{"updates", "release-notes", "github"},
		Description: "Checks for updates and reads their release notes, files issues, and opens draft pull requests for updates and simple changes. What it files is public.",
		Examples:    []string{"What does the newest Alloy change for us?", "Open a pull request that pins the rclone backup image."},
	})
}

// Begin prepares the context of one task for the agent's tools.
type Begin func(ctx context.Context, caller string) (context.Context, error)

// NewServer serves the agent card to anyone and A2A calls to callers.
//
// Both agents keep their conversations in memory, but only the tools of the one that
// reads the cluster open the facts in it.
func NewServer(agent *Agent, begin Begin, callers Callers, card *a2a.AgentCard, memory *Memory) http.Handler {
	rpc := a2asrv.NewJSONRPCHandler(a2asrv.NewHandler(
		&executor{agent: agent, begin: begin, name: card.Name, memory: memory},
		a2asrv.WithCallInterceptors(identify{}),
		a2asrv.WithTaskStore(taskstore.NewInMemory(&taskstore.InMemoryStoreConfig{Authenticator: taskOwner})),
	))
	mux := http.NewServeMux()
	mux.Handle("GET "+a2asrv.WellKnownAgentCardPath, a2asrv.NewStaticAgentCardHandler(card))
	mux.HandleFunc("GET /healthz", func(http.ResponseWriter, *http.Request) {})
	mux.HandleFunc("POST /{$}", func(w http.ResponseWriter, r *http.Request) {
		token, _ := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
		name, ok := callers[sha256.Sum256([]byte(token))]
		if !ok {
			http.Error(w, "unknown caller", http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, maxRequest)
		rpc.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), callerKey{}, name)))
	})
	return mux
}

type executor struct {
	agent  *Agent
	begin  Begin
	name   string
	memory *Memory
}

func (e *executor) Execute(ctx context.Context, call *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(yield func(a2a.Event, error) bool) {
		if call.StoredTask == nil && !yield(a2a.NewSubmittedTask(call, call.Message), nil) {
			return
		}
		if !yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateWorking, nil), nil) {
			return
		}
		ctx, cancel := context.WithTimeout(ctx, runTimeout)
		defer cancel()
		start := time.Now()
		answer, err := e.ask(ctx, call)
		slog.Info("task", "id", call.TaskID, "caller", call.User.Name, "seconds", time.Since(start).Seconds(), "error", err)
		if err != nil {
			// The cause stays in the log: it can hold addresses the caller has no use for.
			text := a2a.NewTextPart("The run failed before it reached an answer. The cause is in cluster-agent's log.")
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateFailed, a2a.NewMessage(a2a.MessageRoleAgent, text)), nil)
			return
		}
		if yield(a2a.NewArtifactEvent(call, a2a.NewTextPart(answer)), nil) {
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateCompleted, nil), nil)
		}
	}
}

func (e *executor) Cancel(_ context.Context, call *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(yield func(a2a.Event, error) bool) {
		yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateCanceled, nil), nil)
	}
}

func (e *executor) ask(ctx context.Context, call *a2asrv.ExecutorContext) (string, error) {
	var text strings.Builder
	for _, part := range call.Message.Parts {
		text.WriteString(part.Text())
	}
	if e.begin != nil {
		var err error
		if ctx, err = e.begin(ctx, call.User.Name); err != nil {
			return "", err
		}
	}
	question := schema.UserMessage(text.String())
	// The caller picks the context ID, so on its own it would open another caller's conversation.
	key := e.name + "/" + call.User.Name + "/" + call.ContextID
	messages, err := e.memory.Messages(key)
	if err != nil {
		slog.Error("conversation not loaded", "error", err)
	}
	messages = append(messages, question)
	answer, err := e.agent.Ask(context.WithValue(ctx, taskKey{}, &memoryTask{session: key}), messages)
	if err != nil {
		return "", err
	}
	messages = append(messages, schema.AssistantMessage(answer, nil))
	if err := e.memory.SaveMessages(key, messages[max(0, len(messages)-maxHistory):]); err != nil {
		slog.Error("conversation not saved", "error", err)
	}
	return answer, nil
}
