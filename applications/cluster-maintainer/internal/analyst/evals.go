package analyst

import (
	"bufio"
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"net/url"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/cloudwego/eino/components/tool"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
)

// OpenObserve's role does not know the prefix, the models or the limits. Only the code
// here holds the agent to them.
const (
	prefix       = "analyst_"
	providerName = "agentgateway"
	datasetName  = "analyst_items"
	folderName   = "analyst"
	models       = "ollama/"

	maxItems = 200
	maxCalls = 100

	maxAnswer  = 2000 // characters of a playground answer
	maxListed  = 20   // experiments
	copyDays   = 7    // how far back a trace is looked for
	resultWait = time.Minute
	resultPoll = 5 * time.Second
)

// evals makes evaluations in OpenObserve and runs experiments with them.
type evals struct {
	traces      traces
	openObserve api.API
	folders     api.API // the same server: prompt folders are in another version of the API
	budget      *budget
	copying     sync.Mutex
}

func newEvals(t traces, dir string) *evals {
	folders := t.openObserve
	folders.URL = strings.Replace(folders.URL, "/api/", "/api/v2/", 1)
	return &evals{traces: t, openObserve: t.openObserve, folders: folders, budget: newBudget(dir)}
}

// Tools write to OpenObserve and spend model calls, so only a conversation with the
// operator gets them.
func (e *evals) Tools() ([]tool.BaseTool, error) {
	config, err1 := agent.NewTool("make_score_config", "Make a score config: what a number that a scorer gives means. Returns its id. It cannot be changed later: make a new one under a new name.", e.makeScoreConfig)
	scorer, err2 := agent.NewTool("make_scorer", "Make a scorer: a model that reads an input and an output and gives a score. Returns its id. It cannot be changed later: make a new one under a new name.", e.makeScorer)
	prompt, err3 := agent.NewTool("save_prompt", "Save a prompt that an experiment can run on each item. Returns its id. It changes no agent. It cannot be changed later: save a new one under a new name.", e.savePrompt)
	items, err4 := agent.NewTool("copy_items", "Copy the whole input of real calls into the dataset, by trace id, for an experiment. Code copies the text, and you do not get to see it. A call that held a secret is left out. The dataset keeps every copy for good and holds at most 200, so copy few.", e.copyItems)
	run, err5 := agent.NewTool("run_experiment", "Run one saved prompt on every item with a tag, and score the answers. At most 100 model calls per experiment. To compare two prompts or models, run one experiment for each with the same tag and the same scorers.", e.runExperiment)
	result, err6 := agent.NewTool("experiment_results", "Read the scores of an experiment by its id, as OpenObserve measured them. It waits up to a minute for the end. Without an id you get your latest experiments.", e.experimentResults)
	try, err7 := agent.NewTool("try_prompt", "Run a prompt once in the playground, on text that you write yourself, and read the answer. It costs one model call.", e.tryPrompt)
	return []tool.BaseTool{config, scorer, prompt, items, run, result, try}, cmp.Or(err1, err2, err3, err4, err5, err6, err7)
}

type object = map[string]any

// send returns the answer to a request. Its errors never hold the text of an answer,
// which can quote an item or a prompt.
func (e *evals) send(ctx context.Context, target api.API, method, path string, body any) ([]byte, error) {
	var in bytes.Buffer
	if body != nil {
		if err := json.NewEncoder(&in).Encode(body); err != nil {
			return nil, err
		}
	}
	req, err := http.NewRequestWithContext(ctx, method, strings.TrimSuffix(target.URL, "/")+path, &in)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	out, err := target.Do(req, http.StatusOK)
	if err == nil {
		return out, nil
	}
	status, _, _ := strings.Cut(err.Error(), ":")
	if !strings.HasPrefix(status, "HTTP ") {
		status = "no usable answer"
	}
	slog.Error("OpenObserve refused", "method", method, "path", path, "status", status)
	if status == "HTTP 409" {
		return nil, errors.New("OpenObserve already has one with this name: choose another name")
	}
	return nil, errors.New("OpenObserve did not do it: " + status)
}

func (e *evals) get(ctx context.Context, path string, out any) error {
	body, err := e.send(ctx, e.openObserve, http.MethodGet, path, nil)
	if err != nil {
		return err
	}
	return decoded(body, out)
}

func (e *evals) post(ctx context.Context, path string, in, out any) error {
	body, err := e.send(ctx, e.openObserve, http.MethodPost, path, in)
	if err != nil {
		return err
	}
	return decoded(body, out)
}

func decoded(body []byte, out any) error {
	if json.Unmarshal(body, out) != nil {
		return errors.New("OpenObserve gave an answer that could not be read")
	}
	return nil
}

type found struct {
	id     string
	models []string
}

// find looks up an object that the apply made, by its name.
func (e *evals) find(ctx context.Context, target api.API, path, name string) (found, error) {
	body, err := e.send(ctx, target, http.MethodGet, path, nil)
	if err != nil {
		return found{}, err
	}
	var out struct {
		List []struct {
			ID, FolderID, Name string
			AvailableModels    []string
		}
	}
	if err := decoded(body, &out); err != nil {
		return found{}, err
	}
	for _, one := range out.List {
		if id := cmp.Or(one.ID, one.FolderID); one.Name == name && id != "" {
			return found{id, one.AvailableModels}, nil
		}
	}
	return found{}, fmt.Errorf("OpenObserve has no %s in %s: the operator's next apply makes it", name, path)
}

// provider returns the id of the provider that serves the model, when the model may be used.
func (e *evals) provider(ctx context.Context, model string) (string, error) {
	if err := allowed(model); err != nil {
		return "", err
	}
	p, err := e.find(ctx, e.openObserve, "/providers", providerName)
	if err == nil && len(p.models) > 0 && !slices.Contains(p.models, model) {
		err = errors.New("there is no such model. These are: " + strings.Join(p.models, ", "))
	}
	return p.id, err
}

func (e *evals) dataset(ctx context.Context) (string, error) {
	d, err := e.find(ctx, e.openObserve, "/datasets", datasetName)
	return d.id, err
}

var (
	nameForm  = regexp.MustCompile(`^[A-Za-z0-9_-]{1,80}$`)
	idForm    = regexp.MustCompile(`^[A-Za-z0-9]{1,40}$`)
	traceForm = regexp.MustCompile(`^[0-9a-f]{32}$`)
)

// own returns the name with the prefix.
func own(name string) (string, error) {
	if !nameForm.MatchString(name) {
		return "", errors.New("a name has 1 to 80 letters, digits, _ or -")
	}
	return prefix + strings.TrimPrefix(name, prefix), nil
}

func ids(all ...string) error {
	for _, id := range all {
		if !idForm.MatchString(id) {
			return errors.New("that is not an id: copy it from what the tool returned")
		}
	}
	return nil
}

// allowed holds back every model but those the operator let whole prompts go to.
func allowed(model string) error {
	if !strings.HasPrefix(model, models) || len(model) == len(models) {
		return fmt.Errorf("only models whose name starts with %s may be used, such as ollama/deepseek-v4.1-flash", models)
	}
	return nil
}

type scoreConfigInput struct {
	Name        string  `json:"name"`
	Description string  `json:"description" jsonschema:"description=What a low and a high score mean"`
	Min         float64 `json:"min"`
	Max         float64 `json:"max"`
}

func (e *evals) makeScoreConfig(ctx context.Context, in scoreConfigInput) (any, error) {
	name, err := own(in.Name)
	if err != nil {
		return nil, err
	}
	if in.Min >= in.Max {
		return nil, errors.New("max must be higher than min")
	}
	var out struct{ EntityID string }
	err = e.post(ctx, "/score_configs", object{
		"name": name, "description": in.Description, "dataType": "numeric", "numericRange": object{"min": in.Min, "max": in.Max},
	}, &out)
	return object{"score_config_id": out.EntityID, "name": name}, err
}

type scorerInput struct {
	Name          string `json:"name"`
	Description   string `json:"description"`
	ScoreConfigID string `json:"score_config_id"`
	Instructions  string `json:"instructions" jsonschema:"description=What the judge reads. It must hold {{input}} and {{output}} and ask for JSON with the keys score and reasoning."`
	Model         string `json:"model" jsonschema:"description=A model whose name starts with ollama/"`
}

func (e *evals) makeScorer(ctx context.Context, in scorerInput) (any, error) {
	name, err := own(in.Name)
	if err := cmp.Or(err, ids(in.ScoreConfigID)); err != nil {
		return nil, err
	}
	if !strings.Contains(in.Instructions, "{{input}}") || !strings.Contains(in.Instructions, "{{output}}") {
		return nil, errors.New("the instructions must hold {{input}} and {{output}}")
	}
	provider, err := e.provider(ctx, in.Model)
	if err != nil {
		return nil, err
	}
	var out struct{ EntityID string }
	err = e.post(ctx, "/scorers", object{"name": name, "description": in.Description, "scorer": object{
		"type": "llm_judge", "template": in.Instructions,
		// The login cannot change a score config, so there is no later version.
		"producesScoreConfigId": in.ScoreConfigID, "producesScoreConfigVersion": 1,
		"params": object{"provider_id": provider, "model": in.Model, "temperature": 0, "output_parsing": "structured", "include_reasoning": true},
	}}, &out)
	return object{"scorer_id": out.EntityID, "name": name}, err
}

type promptInput struct {
	Name   string `json:"name"`
	System string `json:"system,omitempty" jsonschema:"description=The system message"`
	Prompt string `json:"prompt" jsonschema:"description=The user message. {{input}} is where the item goes."`
	Model  string `json:"model" jsonschema:"description=A model whose name starts with ollama/"`
}

func chat(system, prompt string) []object {
	out := []object{{"role": "user", "content": prompt}}
	if system != "" {
		out = append([]object{{"role": "system", "content": system}}, out...)
	}
	return out
}

func (e *evals) savePrompt(ctx context.Context, in promptInput) (any, error) {
	name, err := own(in.Name)
	if err != nil {
		return nil, err
	}
	if !strings.Contains(in.System+in.Prompt, "{{input}}") {
		return nil, errors.New("the prompt must hold {{input}}")
	}
	if _, err := e.provider(ctx, in.Model); err != nil {
		return nil, err
	}
	folder, err := e.find(ctx, e.folders, "/folders/prompts", folderName)
	if err != nil {
		return nil, err
	}
	var out struct{ Prompt struct{ EntityID string } }
	err = e.post(ctx, "/prompts?folder="+url.QueryEscape(folder.id), object{
		"name": name, "type": "chat", "folderId": folder.id, "commitMessage": "made by " + Name,
		"config": object{"model": in.Model}, "payload": chat(in.System, in.Prompt),
	}, &out)
	return object{"prompt_id": out.Prompt.EntityID, "name": name}, err
}

type copyInput struct {
	TraceIDs []string `json:"trace_ids" jsonschema:"description=Exact trace ids of the calls to copy"`
	Kind     string   `json:"kind" jsonschema:"enum=model_call,enum=tool_call"`
	Tool     string   `json:"tool,omitempty" jsonschema:"description=Exact name of the tool when a trace has calls to several"`
	Tag      string   `json:"tag" jsonschema:"description=Name of this group of items. An experiment picks its items by it."`
}

type copied struct {
	Copied        int      `json:"copied"`
	Characters    []int    `json:"characters_of_each"`
	HeldSecret    int      `json:"left_out_because_they_held_a_secret"`
	NotFound      []string `json:"not_found,omitempty"`
	Tag           string   `json:"tag"`
	InDataset     int      `json:"items_in_dataset"`
	NotCopiedWhy  string   `json:"stopped_because,omitempty"`
	RoomInDataset int      `json:"room_left"`
}

func (e *evals) copyItems(ctx context.Context, in copyInput) (any, error) {
	tag, err := own(in.Tag)
	if err != nil {
		return nil, err
	}
	kinds := map[string]string{
		"model_call": `SELECT _timestamp, span_id, trace_id, gateway_caller AS caller, gen_ai_request_model AS made_by, gen_ai_input_messages AS input, gen_ai_output_messages AS output FROM "default"` + where(modelCalls),
		"tool_call":  `SELECT _timestamp, span_id, trace_id, gen_ai_agent_name AS caller, gen_ai_tool_name AS made_by, gen_ai_tool_call_arguments AS input, gen_ai_tool_call_result AS output FROM "default"` + where(toolCalls, filter{"gen_ai_tool_name", in.Tool}),
	}
	sql, ok := kinds[in.Kind]
	if !ok {
		return nil, errors.New("kind is model_call or tool_call")
	}
	slices.Sort(in.TraceIDs)
	in.TraceIDs = slices.Compact(in.TraceIDs)
	for _, id := range in.TraceIDs {
		if !traceForm.MatchString(id) {
			return nil, errors.New("a trace id has 32 hexadecimal digits: copy it from what a tool returned")
		}
	}

	e.copying.Lock()
	defer e.copying.Unlock()
	dataset, err := e.dataset(ctx)
	if err != nil {
		return nil, err
	}
	// OpenObserve only hides a deleted item, so the text of it still counts.
	var held struct{ Total *int }
	if err := e.get(ctx, "/datasets/"+dataset+"/items?includeDeleted=true&from=0&size=1", &held); err != nil {
		return nil, err
	}
	if held.Total == nil {
		return nil, errors.New("OpenObserve did not say how many items the dataset holds")
	}
	out := copied{Characters: []int{}, Tag: tag, InDataset: *held.Total}
	for _, id := range in.TraceIDs {
		if out.InDataset >= maxItems {
			out.NotCopiedWhy = fmt.Sprintf("the dataset holds its limit of %d items", maxItems)
			break
		}
		call, err := e.traces.whole(ctx, sql+" AND trace_id = "+quote(id)+" ORDER BY _timestamp DESC")
		if err != nil {
			return nil, err
		}
		if call.Input == "" {
			out.NotFound = append(out.NotFound, id)
			continue
		}
		// Its end can be cut off, so half a key counts too: the copy stays for good.
		text := strings.Join([]string{call.Input, call.Output, call.Caller, call.MadeBy}, "\n")
		if secret.MatchString(text) || secrets.Found(text) || strings.Contains(text, "<masked>") {
			out.HeldSecret++
			continue
		}
		item := object{
			"entryPoint": "manual", "input": call.Input, "tags": []string{tag},
			"metadata": object{"trace_id": id, "span_id": call.SpanID, "caller": call.Caller, "made_by": call.MadeBy, "kind": in.Kind},
		}
		if call.Output != "" {
			item["expectedOutput"] = call.Output
		}
		var made struct{ Created bool }
		if err := e.post(ctx, "/datasets/"+dataset+"/items", item, &made); err != nil {
			return nil, fmt.Errorf("%d items were copied, and then: %w", out.Copied, err)
		}
		out.Copied++
		out.InDataset++
		out.Characters = append(out.Characters, len([]rune(call.Input)))
	}
	out.RoomInDataset = max(maxItems-out.InDataset, 0)
	return out, nil
}

type call struct {
	SpanID string `json:"span_id"`
	Caller string `json:"caller"`
	MadeBy string `json:"made_by"`
	Input  string `json:"input"`
	Output string `json:"output"`
}

// whole returns the newest call that sql finds, with its whole text. Never give what it
// returns to the model: nothing masked it.
func (t traces) whole(ctx context.Context, sql string) (call, error) {
	for back := range copyDays {
		in := lastDay(time.Duration(back) * day)
		var out struct{ Hits []call }
		if err := t.ask(ctx, "traces", sql, in, 1, &out); err != nil {
			return call{}, err
		}
		if len(out.Hits) > 0 {
			return out.Hits[0], nil
		}
	}
	return call{}, nil
}

type experimentInput struct {
	Name      string   `json:"name"`
	PromptID  string   `json:"prompt_id"`
	Model     string   `json:"model,omitempty" jsonschema:"description=Run the prompt on this model instead of its own. The name starts with ollama/"`
	Tag       string   `json:"tag" jsonschema:"description=The tag of the items that copy_items returned"`
	ScorerIDs []string `json:"scorer_ids"`
}

func (e *evals) runExperiment(ctx context.Context, in experimentInput) (any, error) {
	name, err1 := own(in.Name)
	tag, err2 := own(in.Tag)
	if err := cmp.Or(err1, err2, ids(append(in.ScorerIDs, in.PromptID)...)); err != nil {
		return nil, err
	}
	if len(in.ScorerIDs) == 0 {
		return nil, errors.New("an experiment needs a scorer")
	}
	task, provider, err := e.task(ctx, in.PromptID, in.Model)
	if err != nil {
		return nil, err
	}
	var scorers []object
	for _, id := range in.ScorerIDs {
		if err := e.judges(ctx, provider, id); err != nil {
			return nil, err
		}
		scorers = append(scorers, object{"id": id})
	}
	dataset, err := e.dataset(ctx)
	if err != nil {
		return nil, err
	}
	var rows struct{ SnapshotVersion *int }
	if err := e.get(ctx, "/datasets/"+dataset+"/rows?from=0&size=1", &rows); err != nil {
		return nil, err
	}
	if rows.SnapshotVersion == nil {
		return nil, errors.New("OpenObserve did not give the version of the dataset")
	}
	body := object{
		"name": name, "datasetId": dataset, "datasetVersion": *rows.SnapshotVersion, "datasetFilter": object{"tags": []string{tag}},
		"scorers": scorers, "trialCount": 1, "confirmCostEstimate": true, "task": task,
	}
	calls, err := e.count(ctx, body)
	if err != nil {
		return nil, err
	}
	if calls > maxCalls {
		return nil, fmt.Errorf("not started: this takes %d model calls, and the limit is %d per experiment. Use fewer items or scorers", calls, maxCalls)
	}
	if err := e.budget.spend(calls); err != nil {
		return nil, err
	}
	var made struct{ Experiment struct{ ID string } }
	if err := e.post(ctx, "/experiments", body, &made); err != nil {
		return nil, err
	}
	return object{"experiment_id": made.Experiment.ID, "name": name, "model_calls": calls, "state": "running"}, nil
}

// task runs a saved prompt on a model that is named here, so that the prompt's own model
// cannot change between this check and the run.
func (e *evals) task(ctx context.Context, prompt, model string) (task object, provider string, err error) {
	var saved struct{ LatestVersion int }
	if err := e.get(ctx, "/prompts/"+prompt, &saved); err != nil {
		return nil, "", err
	}
	var version struct{ Config struct{ Model string } }
	if err := e.get(ctx, fmt.Sprintf("/prompts/%s/versions/%d", prompt, saved.LatestVersion), &version); err != nil {
		return nil, "", err
	}
	if err := allowed(version.Config.Model); err != nil {
		return nil, "", fmt.Errorf("the saved prompt uses another model: %w", err)
	}
	model = cmp.Or(model, version.Config.Model)
	if provider, err = e.provider(ctx, model); err != nil {
		return nil, "", err
	}
	return object{
		"type": "prompt_ref", "id": prompt, "version": saved.LatestVersion, "providerId": provider,
		"paramsOverrides": object{"model": model},
	}, provider, nil
}

// judges returns nil for a scorer that sends the text only where it may go.
func (e *evals) judges(ctx context.Context, provider, id string) error {
	var scorer struct {
		ScorerType string
		Params     struct {
			ProviderID string `json:"provider_id"`
			Model      string `json:"model"`
		}
	}
	if err := e.get(ctx, "/scorers/"+id, &scorer); err != nil {
		return err
	}
	if scorer.ScorerType != "llm_judge" || scorer.Params.ProviderID != provider {
		return fmt.Errorf("scorer %s does not judge through the provider %s, so it may not get the text", id, providerName)
	}
	if err := allowed(scorer.Params.Model); err != nil {
		return fmt.Errorf("scorer %s uses another model: %w", id, err)
	}
	return nil
}

// count asks how many model calls an experiment takes. The answer also holds items, which
// stay here.
func (e *evals) count(ctx context.Context, body object) (int, error) {
	var preview struct {
		CostEstimate struct{ Dimensions []struct{ CallCount *int } }
	}
	if err := e.post(ctx, "/experiments/preview", body, &preview); err != nil {
		return 0, fmt.Errorf("not started, because its model calls could not be counted. Does an item have this tag? %w", err)
	}
	calls := 0
	for _, dimension := range preview.CostEstimate.Dimensions {
		if dimension.CallCount == nil || *dimension.CallCount < 0 {
			calls = 0
			break
		}
		calls += *dimension.CallCount
	}
	if calls == 0 {
		return 0, errors.New("not started: OpenObserve did not say how many model calls it takes")
	}
	return calls, nil
}

type resultsInput struct {
	ID string `json:"experiment_id,omitempty"`
}

type experiment struct {
	ID, Name        string
	CreatedAt       int64
	ExecutionStatus string
	ScoringStatus   string
	TaskOutcomes    struct{ Total, Succeeded int }
	ScoreSummaries  []struct {
		Name        string
		SampleCount int
		Value       struct{ Mean *float64 }
	}
}

func (x experiment) running() bool {
	going := []string{"", "pending", "running"}
	return slices.Contains(going, x.ExecutionStatus) ||
		x.ExecutionStatus != "cancelled" && slices.Contains(going, x.ScoringStatus)
}

func (e *evals) experimentResults(ctx context.Context, in resultsInput) (any, error) {
	if in.ID == "" {
		return e.latest(ctx)
	}
	if err := ids(in.ID); err != nil {
		return nil, err
	}
	var out struct{ Experiment experiment }
	for start := time.Now(); ; {
		if err := e.get(ctx, "/experiments/"+in.ID, &out); err != nil {
			return nil, err
		}
		if !out.Experiment.running() || time.Since(start) >= resultWait {
			break
		}
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-time.After(resultPoll):
		}
	}
	x := out.Experiment
	answer := object{"experiment_id": in.ID, "name": masked(x.Name), "items": x.TaskOutcomes.Total}
	if x.running() {
		answer["state"] = "still running, so there is no score yet: look again later"
		return answer, nil
	}
	// One call that failed makes the whole run failed or completed_with_errors, and the
	// means are still right for the other items.
	answer["state"] = "ended: answers " + masked(x.ExecutionStatus) + ", scoring " + masked(x.ScoringStatus)
	answer["items_answered"] = x.TaskOutcomes.Succeeded
	var scores []object
	for _, s := range x.ScoreSummaries {
		scores = append(scores, object{"name": masked(s.Name), "mean": s.Value.Mean, "items_scored": s.SampleCount, "items_without_score": x.TaskOutcomes.Total - s.SampleCount})
	}
	answer["scores"] = scores
	return answer, nil
}

func (e *evals) latest(ctx context.Context) (any, error) {
	var out struct{ List []experiment }
	if err := e.get(ctx, "/experiments", &out); err != nil {
		return nil, err
	}
	mine := slices.DeleteFunc(out.List, func(x experiment) bool { return !strings.HasPrefix(x.Name, prefix) })
	slices.SortFunc(mine, func(a, b experiment) int { return cmp.Compare(b.CreatedAt, a.CreatedAt) })
	var listed []object
	for _, x := range mine[:min(len(mine), maxListed)] {
		listed = append(listed, object{"experiment_id": x.ID, "name": masked(x.Name), "started": time.UnixMilli(x.CreatedAt).UTC().Format(time.RFC3339)})
	}
	if listed == nil {
		return "you ran no experiment yet", nil
	}
	return listed, nil
}

type tryInput struct {
	System string `json:"system,omitempty"`
	Prompt string `json:"prompt" jsonschema:"description=The user message. {{input}} is replaced by input."`
	Input  string `json:"input,omitempty" jsonschema:"description=An example that you made up"`
	Model  string `json:"model" jsonschema:"description=A model whose name starts with ollama/"`
}

func (e *evals) tryPrompt(ctx context.Context, in tryInput) (any, error) {
	provider, err := e.provider(ctx, in.Model)
	if err != nil {
		return nil, err
	}
	if err := e.budget.spend(1); err != nil {
		return nil, err
	}
	body, err := e.send(ctx, e.openObserve, http.MethodPost, "/playground/run", object{
		"column": object{"providerId": provider, "model": in.Model, "messages": chat(in.System, in.Prompt)},
		"row":    object{"input": in.Input},
	})
	if err != nil {
		return nil, err
	}
	text, err := streamed(body)
	if err != nil {
		return nil, err
	}
	return compact(object{"answer": clip(masked(text), maxAnswer)})
}

// streamed joins the parts of an answer that OpenObserve sends as events.
func streamed(body []byte) (string, error) {
	var out strings.Builder
	lines := bufio.NewScanner(bytes.NewReader(body))
	lines.Buffer(nil, len(body)+1)
	done := false
	for lines.Scan() {
		data, ok := strings.CutPrefix(lines.Text(), "data:")
		if !ok {
			continue
		}
		var event struct{ Type, Content string }
		if json.Unmarshal([]byte(data), &event) != nil {
			continue
		}
		switch event.Type {
		case "delta":
			out.WriteString(event.Content)
		case "done":
			done = true
		}
	}
	if !done {
		return "", errors.New("the model did not finish its answer")
	}
	return out.String(), nil
}
