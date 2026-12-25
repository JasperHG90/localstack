package agent

import (
	"context"
	"errors"
	"net/http"

	"github.com/cloudwego/eino-ext/components/model/openai"
	"github.com/cloudwego/eino/adk"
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
		Name: name, Description: name, Instruction: instruction, Model: chat,
		ToolsConfig:   adk.ToolsConfig{ToolsNodeConfig: compose.ToolsNodeConfig{Tools: tools}},
		MaxIterations: steps,
	})
	if err != nil {
		return nil, err
	}
	return &Agent{runner: adk.NewRunner(ctx, adk.RunnerConfig{Agent: agent})}, nil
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
