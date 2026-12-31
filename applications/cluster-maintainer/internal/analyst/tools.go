package analyst

import (
	"cmp"
	"context"
	"errors"
	"slices"
	"strings"
	"time"

	"github.com/cloudwego/eino/components/tool"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
)

// Tools are the only ways the model can see the traces. It picks filters, and code
// writes the SQL.
func (t traces) Tools() ([]tool.BaseTool, error) {
	models, err1 := agent.NewTool("model_calls", "Look up calls to the language models, newest first: time, caller, model, HTTP status, tokens, seconds, session and trace id. With count_by you get counts per value instead. The text of a prompt or an answer is not here.", t.modelCalls)
	tools, err2 := agent.NewTool("tool_calls", "Look up tool calls that agents made, newest first: agent, tool, the start of the arguments and of the result, session and trace id. With count_by you get counts per value instead. A tool call has no status: maybe_error only means that the word error stands near the start of the result.", t.toolCalls)
	scores, err3 := agent.NewTool("scores", "Look up the scores that evaluations gave to calls, newest first: name, status, value and trace id. With count_by you get the number, the mean and the highest per name instead.", t.scoresOf)
	return []tool.BaseTool{models, tools, scores}, cmp.Or(err1, err2, err3)
}

// span is the part of each tool's input that bounds the query.
type span struct {
	Hours    int `json:"hours,omitempty" jsonschema:"description=Length of the window. Default 24 and at most 24."`
	EndedAgo int `json:"ended_hours_ago,omitempty" jsonschema:"description=End the window this many hours ago instead of now."`
	Limit    int `json:"limit,omitempty" jsonschema:"description=Most rows to return. Default 20 and at most 200."`
}

func (s span) window() window {
	return window{time.Now().Add(-time.Duration(max(s.EndedAgo, 0)) * time.Hour), time.Duration(min(cmp.Or(max(s.Hours, 0), 24), 24)) * time.Hour}
}

func (s span) rows() int { return min(cmp.Or(max(s.Limit, 0), 20), maxRows) }

type modelCallsInput struct {
	Caller  string `json:"caller,omitempty" jsonschema:"description=Exact name of the agent that called"`
	Model   string `json:"model,omitempty" jsonschema:"description=Exact name of the model"`
	Status  string `json:"status,omitempty" jsonschema:"description=Exact HTTP status such as 403"`
	Session string `json:"session,omitempty" jsonschema:"description=Exact session id"`
	TraceID string `json:"trace_id,omitempty" jsonschema:"description=Exact trace id"`
	Failed  bool   `json:"failed,omitempty" jsonschema:"description=Only calls with status 400 or higher"`
	CountBy string `json:"count_by,omitempty" jsonschema:"enum=caller,enum=model,enum=status,enum=session"`
	span
}

type toolCallsInput struct {
	Agent      string `json:"agent,omitempty" jsonschema:"description=Exact name of the agent that called"`
	Tool       string `json:"tool,omitempty" jsonschema:"description=Exact name of the tool"`
	Session    string `json:"session,omitempty" jsonschema:"description=Exact session id"`
	TraceID    string `json:"trace_id,omitempty" jsonschema:"description=Exact trace id"`
	MaybeError bool   `json:"maybe_error,omitempty" jsonschema:"description=Only calls with the word error near the start of the result"`
	CountBy    string `json:"count_by,omitempty" jsonschema:"enum=agent,enum=tool,enum=session"`
	span
}

type scoresInput struct {
	Name    string `json:"name,omitempty" jsonschema:"description=Exact name of the score"`
	TraceID string `json:"trace_id,omitempty" jsonschema:"description=Exact trace id"`
	CountBy string `json:"count_by,omitempty" jsonschema:"enum=name"`
	span
}

// filter is a column and the exact value it must have, if any.
type filter struct{ column, value string }

func where(rows string, filters ...filter) string {
	conditions := []string{}
	if rows != "" {
		conditions = append(conditions, rows)
	}
	for _, f := range filters {
		if f.value != "" {
			conditions = append(conditions, f.column+" = "+quote(f.value))
		}
	}
	if len(conditions) == 0 {
		return ""
	}
	return " WHERE " + strings.Join(conditions, " AND ")
}

// column returns the column behind a value of count_by.
func column(columns []filter, name string) (string, error) {
	i := slices.IndexFunc(columns, func(f filter) bool { return f.value == name })
	if i < 0 {
		return "", errors.New("count_by does not know " + quote(name))
	}
	return columns[i].column, nil
}

func (t traces) modelCalls(ctx context.Context, in modelCallsInput) (any, error) {
	rows := modelCalls
	if in.Failed {
		rows += " AND " + failed
	}
	from := ` FROM "default"` + where(rows, filter{"gateway_caller", in.Caller}, filter{"gen_ai_request_model", in.Model},
		filter{"http_response_status_code", in.Status}, filter{"gen_ai_conversation_id", in.Session}, filter{"trace_id", in.TraceID})
	sql := `SELECT _timestamp, gateway_caller AS caller, gen_ai_request_model AS model, http_response_status_code AS status, gen_ai_usage_input_tokens AS input_tokens, gen_ai_usage_output_tokens AS output_tokens, round(duration / 1000000.0, 1) AS seconds, gen_ai_conversation_id AS session, trace_id` + from + ` ORDER BY _timestamp DESC`
	if in.CountBy != "" {
		by, err := column([]filter{{"gateway_caller", "caller"}, {"gen_ai_request_model", "model"}, {"http_response_status_code", "status"}, {"gen_ai_conversation_id", "session"}}, in.CountBy)
		if err != nil {
			return nil, err
		}
		sql = `SELECT ` + by + ` AS ` + in.CountBy + `, ` + callSums + `, max(trace_id) AS trace_id` + from + ` GROUP BY ` + by + ` ORDER BY calls DESC`
	}
	return t.answer(ctx, t.calls, sql, in.span)
}

func (t traces) toolCalls(ctx context.Context, in toolCallsInput) (any, error) {
	rows := toolCalls
	if in.MaybeError {
		rows += " AND " + maybeError
	}
	from := ` FROM "default"` + where(rows, filter{"gen_ai_agent_name", in.Agent}, filter{"gen_ai_tool_name", in.Tool},
		filter{"gen_ai_conversation_id", in.Session}, filter{"trace_id", in.TraceID})
	sql := `SELECT _timestamp, gen_ai_agent_name AS agent, gen_ai_tool_name AS tool, gen_ai_tool_call_arguments AS arguments, gen_ai_tool_call_result AS result, gen_ai_conversation_id AS session, trace_id` + from + ` ORDER BY _timestamp DESC`
	if in.CountBy != "" {
		by, err := column([]filter{{"gen_ai_agent_name", "agent"}, {"gen_ai_tool_name", "tool"}, {"gen_ai_conversation_id", "session"}}, in.CountBy)
		if err != nil {
			return nil, err
		}
		sql = `SELECT ` + by + ` AS ` + in.CountBy + `, ` + toolSums + `, max(trace_id) AS trace_id` + from + ` GROUP BY ` + by + ` ORDER BY calls DESC`
	}
	return t.answer(ctx, t.calls, sql, in.span)
}

func (t traces) scoresOf(ctx context.Context, in scoresInput) (any, error) {
	from := ` FROM "_llm_scores"` + where("", filter{"name", in.Name}, filter{"trace_id", in.TraceID})
	sql := `SELECT _timestamp, name, status, value_numeric AS value, trace_id` + from + ` ORDER BY _timestamp DESC`
	if in.CountBy != "" {
		if _, err := column([]filter{{"name", "name"}}, in.CountBy); err != nil {
			return nil, err
		}
		sql = `SELECT name, count(*) AS scores, round(avg(value_numeric), 3) AS mean, max(value_numeric) AS highest` + from + ` GROUP BY name ORDER BY scores DESC`
	}
	return t.answer(ctx, t.scores, sql, in.span)
}

type query func(ctx context.Context, sql string, in window, rows int) ([]row, error)

func (t traces) answer(ctx context.Context, read query, sql string, in span) (any, error) {
	rows, err := read(ctx, sql, in.window(), in.rows())
	if err != nil {
		return nil, err
	}
	if len(rows) == 0 {
		return "nothing matches in this window", nil
	}
	return compact(rows)
}
