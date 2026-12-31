// Package server is the A2A front door the agents share: who may call, and each
// caller's conversations.
package server

import (
	"context"
	"crypto/sha256"
	"fmt"
	"io"
	"iter"
	"log/slog"
	"maps"
	"net/http"
	"net/url"
	"os"
	"slices"
	"strings"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
	"github.com/a2aproject/a2a-go/v2/a2asrv/taskstore"
	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

const (
	RunTimeout = 8 * time.Minute // for a question, under the edge's 600 seconds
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
// caller only its own tasks. Agents can share a name, so nobody gets a list of tasks:
// the gateway refuses one too, but reads {"method": "SendMessage", "Method":
// "ListTasks"} differently from Go.
type identify struct {
	a2asrv.PassthroughCallInterceptor
}

func (identify) Before(ctx context.Context, call *a2asrv.CallContext, _ *a2asrv.Request) (context.Context, any, error) {
	name, _ := ctx.Value(callerKey{}).(string)
	call.User = a2asrv.NewAuthenticatedUser(name, nil)
	if call.Method() == "ListTasks" {
		return ctx, nil, a2a.ErrUnsupportedOperation
	}
	return ctx, nil, nil
}

func taskOwner(ctx context.Context) (string, error) {
	if call, ok := a2asrv.CallContextFrom(ctx); ok && call.User != nil && call.User.Name != "" {
		return call.User.Name, nil
	}
	return "", a2a.ErrUnauthenticated
}

// NewCard describes an agent with one skill.
func NewCard(name, description, publicURL string, skill a2a.AgentSkill) *a2a.AgentCard {
	return &a2a.AgentCard{
		Name: name, Description: description, Version: "0.1.0",
		SupportedInterfaces: []*a2a.AgentInterface{a2a.NewAgentInterface(publicURL, a2a.TransportProtocolJSONRPC)},
		DefaultInputModes:   []string{"text/plain"},
		DefaultOutputModes:  []string{"text/plain"},
		Capabilities:        a2a.AgentCapabilities{Streaming: true},
		Skills:              []a2a.AgentSkill{skill},
	}
}

// Begin prepares the context of one task for the agent's tools. The session names
// the caller's conversation, and messages are what the model is about to read of it.
type Begin func(ctx context.Context, session string, messages []*schema.Message) (context.Context, error)

// Conversations keeps the messages of each session.
type Conversations interface {
	Messages(session string) ([]*schema.Message, error)
	SaveMessages(session string, messages []*schema.Message) error
}

// Task is a fixed piece of work, for a caller that may not ask a question. It has
// no conversation.
type Task struct {
	// Prompt is for the model. Without one no model runs, and Begin is not called.
	Prompt  string
	Timeout time.Duration
	Begin   func(context.Context) (context.Context, error)
	// Answer replaces the model's words, which go to the log only.
	Answer func(context.Context) string
}

// Config is one agent's server.
type Config struct {
	Agent         *agent.Agent
	Begin         Begin
	Card          *a2a.AgentCard
	Callers       Callers
	Refused       []string // callers turned away even when Callers names them
	Conversations Conversations
	// Reply returns what a caller gets of the model's answer, which is also all that
	// its conversation keeps. Without it the caller gets everything.
	Reply func(ctx context.Context, caller, answer string) string
	// Opening is what a new conversation starts with, as if the caller had sent it. It may
	// be nil, or return nothing.
	Opening func() string
	// Footer stands under each answer of the model. The conversation does not keep it,
	// so that the model does not learn to write one. It may be nil.
	Footer func() string
	// Task returns the work that a message asks for, nil when the caller may ask a
	// question, or why the message is refused. It may be nil.
	Task func(caller string, message *a2a.Message) (*Task, error)
	// Metrics adds the agent's own counts for Prometheus. It may be nil.
	Metrics func(io.Writer)
}

// New serves the agent card and the counts for Prometheus to anyone, and A2A calls to callers.
func New(c Config) http.Handler {
	names := slices.DeleteFunc(slices.Collect(maps.Values(c.Callers)), func(name string) bool { return slices.Contains(c.Refused, name) })
	counts := newMetrics(names, c.Metrics)
	rpc := a2asrv.NewJSONRPCHandler(a2asrv.NewHandler(
		&executor{c, counts},
		a2asrv.WithCallInterceptors(identify{}),
		a2asrv.WithTaskStore(taskstore.NewInMemory(&taskstore.InMemoryStoreConfig{Authenticator: taskOwner})),
	))
	mux := http.NewServeMux()
	mux.Handle("GET "+a2asrv.WellKnownAgentCardPath, a2asrv.NewStaticAgentCardHandler(c.Card))
	mux.Handle("GET /metrics", counts)
	mux.HandleFunc("GET /healthz", func(http.ResponseWriter, *http.Request) {})
	mux.HandleFunc("POST /{$}", func(w http.ResponseWriter, r *http.Request) {
		token, _ := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
		name, ok := c.Callers[sha256.Sum256([]byte(token))]
		if !ok {
			http.Error(w, "unknown caller", http.StatusUnauthorized)
			return
		}
		if slices.Contains(c.Refused, name) {
			http.Error(w, "this caller may not use this agent", http.StatusForbidden)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, maxRequest)
		rpc.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), callerKey{}, name)))
	})
	return mux
}

type executor struct {
	Config
	counts *metrics
}

func (e *executor) Execute(ctx context.Context, call *a2asrv.ExecutorContext) iter.Seq2[a2a.Event, error] {
	return func(yield func(a2a.Event, error) bool) {
		task, err := e.task(call)
		if err != nil {
			slog.Warn("task refused", "id", call.TaskID, "caller", call.User.Name)
			e.counts.ended(call.User.Name, "refused", 0)
			refused := a2a.NewSubmittedTask(call, call.Message)
			refused.Status = a2a.TaskStatus{State: a2a.TaskStateRejected, Message: a2a.NewMessage(a2a.MessageRoleAgent, a2a.NewTextPart(err.Error()))}
			yield(refused, nil)
			return
		}
		message := call.Message
		if task != nil && task.Prompt == "" {
			// Nobody reads it, and the store keeps every task until the program stops.
			message = a2a.NewMessage(a2a.MessageRoleUser, a2a.NewTextPart(""))
		}
		if call.StoredTask == nil && !yield(a2a.NewSubmittedTask(call, message), nil) {
			return
		}
		if !yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateWorking, nil), nil) {
			return
		}
		timeout := RunTimeout
		if task != nil {
			timeout = task.Timeout
		}
		ctx, cancel := context.WithTimeout(ctx, timeout)
		defer cancel()
		// The caller picks the context ID, which may hold what a header may not.
		ctx = api.WithSession(ctx, e.Card.Name+"/"+call.User.Name+"/"+url.PathEscape(call.ContextID))
		start := time.Now()
		var answer string
		if task != nil {
			answer, err = e.work(ctx, task)
		} else {
			answer, err = e.ask(ctx, call)
		}
		took, result := time.Since(start), "completed"
		if err != nil {
			result = "failed"
		}
		slog.Info("task", "id", call.TaskID, "caller", call.User.Name, "seconds", took.Seconds(), "error", err)
		e.counts.ended(call.User.Name, result, took)
		if err != nil {
			// The cause stays in the log: it can hold addresses the caller has no use for.
			text := a2a.NewTextPart("The run failed before it reached an answer. The cause is in the log of " + e.Card.Name + ". " + answer)
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateFailed, a2a.NewMessage(a2a.MessageRoleAgent, text)), nil)
			return
		}
		if yield(a2a.NewArtifactEvent(call, a2a.NewTextPart(answer)), nil) {
			yield(a2a.NewStatusUpdateEvent(call, a2a.TaskStateCompleted, nil), nil)
		}
	}
}

func (e *executor) task(call *a2asrv.ExecutorContext) (*Task, error) {
	if e.Task == nil {
		return nil, nil
	}
	return e.Task(call.User.Name, call.Message)
}

// work returns the task's answer even when the run failed, since part of it may be done.
func (e *executor) work(ctx context.Context, task *Task) (string, error) {
	if task.Prompt == "" {
		return task.Answer(ctx), nil
	}
	ctx, err := task.Begin(ctx)
	if err != nil {
		return "", err
	}
	said, err := e.Agent.Ask(ctx, []*schema.Message{schema.UserMessage(task.Prompt)})
	slog.Info("task ended", "model", said)
	return task.Answer(ctx), err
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
	// The caller picks the context ID, so on its own it would open another caller's conversation.
	session := e.Card.Name + "/" + call.User.Name + "/" + call.ContextID
	messages, err := e.Conversations.Messages(session)
	if err != nil {
		slog.Error("conversation not loaded", "error", err)
	}
	if len(messages) == 0 && e.Opening != nil {
		if opening := e.Opening(); opening != "" {
			messages = append(messages, schema.UserMessage(opening))
		}
	}
	messages = append(messages, schema.UserMessage(text.String()))
	ctx, err = e.Begin(ctx, session, messages)
	if err != nil {
		return "", err
	}
	answer, err := e.Agent.Ask(ctx, messages)
	if err != nil {
		return "", err
	}
	if e.Reply != nil {
		answer = e.Reply(ctx, call.User.Name, answer)
	}
	messages = append(messages, schema.AssistantMessage(answer, nil))
	if err := e.Conversations.SaveMessages(session, messages[max(0, len(messages)-maxHistory):]); err != nil {
		slog.Error("conversation not saved", "error", err)
	}
	if e.Footer != nil {
		answer += "\n\n" + e.Footer()
	}
	return answer, nil
}
