package agent_test

import (
	"context"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
	"github.com/cloudwego/eino/components/tool"
	"github.com/cloudwego/eino/components/tool/utils"
	"github.com/cloudwego/eino/schema"
)

func TestTheModelAnswersOnItsLastTurn(t *testing.T) {
	model := testkit.NewFakeModel(t, func(request string) string {
		if strings.Contains(request, `"tools"`) {
			return testkit.CallTool("look", `{}`)
		}
		return `{"role":"assistant","content":"what I saw so far"}`
	})
	look, err := utils.InferTool("look", "Looks.", func(context.Context, struct{}) (string, error) { return "seen", nil })
	if err != nil {
		t.Fatal(err)
	}
	a, err := agent.New(context.Background(), model.Config(t), "test", "Look.", []tool.BaseTool{look}, 4)
	if err != nil {
		t.Fatal(err)
	}
	earlier := []*schema.Message{schema.UserMessage("one"), schema.AssistantMessage("1", nil), schema.UserMessage("two"), schema.AssistantMessage("2", nil)}
	answer, err := a.Ask(context.Background(), append(earlier, schema.UserMessage("all well?")))
	if err != nil || answer != "what I saw so far" || len(model.Requests) != 4 {
		t.Fatalf("%q after %d turns: %v", answer, len(model.Requests), err)
	}
	if !strings.Contains(model.Requests[3], "no more tool calls") {
		t.Errorf("the model is not told to answer: %s", model.Requests[3])
	}
}

func TestACallOnTheLastTurnDoesNotLoseTheAnswer(t *testing.T) {
	stray := `"tool_calls":[{"id":"c9","type":"function","function":{"name":"look","arguments":"{}"}}]`
	for name, last := range map[string][]string{
		"beside the answer":     {`{"role":"assistant","content":"what I saw",` + stray + `}`},
		"beside a blank":        {`{"role":"assistant","content":"\n",` + stray + `}`, `{"role":"assistant","content":"what I saw"}`},
		"instead of the answer": {`{"role":"assistant","content":"",` + stray + `}`, `{"role":"assistant","content":"what I saw"}`},
	} {
		t.Run(name, func(t *testing.T) {
			looks := 0
			model := testkit.NewFakeModel(t, func(request string) string {
				if strings.Contains(request, `"tools"`) {
					return testkit.CallTool("look", `{}`)
				}
				reply := last[0]
				last = last[1:]
				return reply
			})
			look, err := utils.InferTool("look", "Looks.", func(context.Context, struct{}) (string, error) { looks++; return "seen", nil })
			if err != nil {
				t.Fatal(err)
			}
			a, err := agent.New(context.Background(), model.Config(t), "test", "Look.", []tool.BaseTool{look}, 3)
			if err != nil {
				t.Fatal(err)
			}
			answer, err := a.Ask(context.Background(), []*schema.Message{schema.UserMessage("all well?")})
			if err != nil || answer != "what I saw" || looks != 2 || len(last) != 0 {
				t.Errorf("%q after %d looks: %v", answer, looks, err)
			}
		})
	}
}
