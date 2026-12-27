package agent

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"slices"
	"strings"

	"github.com/cloudwego/eino-ext/components/model/openai"
	"github.com/cloudwego/eino/adk"
	"github.com/cloudwego/eino/components/model"
	"github.com/cloudwego/eino/components/tool"
	"github.com/cloudwego/eino/compose"
	"github.com/cloudwego/eino/schema"
)

// ModelConfig is the OpenAI-compatible endpoint that serves the model.
type ModelConfig struct {
	URL, Name string
	Client    *http.Client
}

// Agent runs the model and its tools until it has an answer.
type Agent struct{ runner *adk.Runner }

// New returns an agent that takes at most steps turns.
func New(ctx context.Context, m ModelConfig, name, instruction string, tools []tool.BaseTool, steps int) (*Agent, error) {
	// Client sets the real credential. The library refuses an empty key.
	chat, err := openai.NewChatModel(ctx, &openai.ChatModelConfig{
		BaseURL: m.URL, Model: m.Name, APIKey: "set-by-client", HTTPClient: m.Client,
	})
	if err != nil {
		return nil, err
	}
	agent, err := adk.NewChatModelAgent(ctx, &adk.ChatModelAgentConfig{
		Name: name, Description: name, Instruction: instruction, Model: answering{chat},
		ToolsConfig:   adk.ToolsConfig{ToolsNodeConfig: compose.ToolsNodeConfig{Tools: tools}},
		MaxIterations: steps,
		Handlers:      []adk.ChatModelAgentMiddleware{&lastTurn{&adk.BaseChatModelAgentMiddleware{}, steps}},
	})
	if err != nil {
		return nil, err
	}
	return &Agent{runner: adk.NewRunner(ctx, adk.RunnerConfig{Agent: agent})}, nil
}

const answerNow = "You have no more tool calls. Answer now from what you have seen, and say what you did not get to check."

// lastTurn makes the model answer on its last turn. Without it, a wide question
// uses every turn on tools and ends in an error.
type lastTurn struct {
	*adk.BaseChatModelAgentMiddleware
	steps int
}

func (l *lastTurn) BeforeModelRewriteState(ctx context.Context, state *adk.ChatModelAgentState, _ *adk.ModelContext) (context.Context, *adk.ChatModelAgentState, error) {
	taken := 0
	for _, message := range slices.Backward(state.Messages) {
		if message.Role == schema.User {
			break
		}
		if message.Role == schema.Assistant {
			taken++
		}
	}
	if taken < l.steps-1 {
		return ctx, state, nil
	}
	last := *state
	last.ToolInfos = nil
	last.Messages = append(slices.Clone(state.Messages), schema.UserMessage(answerNow))
	return ctx, &last, nil
}

// answering holds the model to its last turn. The model may call a tool that the
// request did not offer, next to its answer or instead of it. The run would end
// on that call and lose the answer.
type answering struct{ model.BaseChatModel }

func (a answering) Generate(ctx context.Context, messages []*schema.Message, opts ...model.Option) (*schema.Message, error) {
	message, err := a.BaseChatModel.Generate(ctx, messages, opts...)
	if len(model.GetCommonOptions(nil, opts...).Tools) > 0 {
		return message, err
	}
	if err == nil && strings.TrimSpace(message.Content) == "" {
		message, err = a.BaseChatModel.Generate(ctx, messages, opts...)
	}
	if err != nil {
		return nil, err
	}
	for _, call := range message.ToolCalls {
		slog.WarnContext(ctx, "dropped a tool call on the last turn", "tool", call.Function.Name)
	}
	answer := *message
	answer.ToolCalls = nil
	return &answer, nil
}

// Ask returns the model's final answer to the last of messages.
func (a *Agent) Ask(ctx context.Context, messages []*schema.Message) (string, error) {
	var answer string
	events := a.runner.Run(ctx, messages)
	for {
		event, ok := events.Next()
		if !ok {
			break
		}
		if event.Err != nil {
			return "", event.Err
		}
		if event.Output == nil || event.Output.MessageOutput == nil {
			continue
		}
		message, err := event.Output.MessageOutput.GetMessage()
		if err != nil {
			return "", err
		}
		if message.Role == schema.Assistant && len(message.ToolCalls) == 0 {
			answer = message.Content
		}
	}
	if answer == "" {
		return "", errors.New("the model gave no answer")
	}
	return answer, nil
}
