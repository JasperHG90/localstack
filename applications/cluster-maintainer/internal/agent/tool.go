package agent

import (
	"context"
	"encoding/json"

	"github.com/cloudwego/eino/components/tool"
	"github.com/cloudwego/eino/components/tool/utils"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

// MaxResult bounds what one tool call may add to the model's context.
const MaxResult = 16_000

// NewTool turns a failure into an answer the model can read and act on. An error
// from a tool would end the whole run.
func NewTool[In any](name, description string, call func(context.Context, In) (any, error), options ...utils.Option) (tool.InvokableTool, error) {
	return utils.InferTool(name, description, func(ctx context.Context, in In) (string, error) {
		out, err := call(ctx, in)
		if err != nil {
			return "error: " + err.Error(), ctx.Err()
		}
		if text, ok := out.(string); ok {
			return api.Clip(text, MaxResult), nil
		}
		body, err := json.Marshal(out)
		return api.Clip(string(body), MaxResult), err
	}, options...)
}
