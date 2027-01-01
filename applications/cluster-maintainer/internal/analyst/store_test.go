package analyst

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

// sent is one request to OpenObserve that is no search.
type sent struct {
	method, path, query, body string
	in                        object
}

// store is the part of OpenObserve that keeps evaluations. It answers as v1.2.0 did in
// spike:trace-analyst-evals/1 and spike:trace-analyst-evals/3, and in a local run of it.
type store struct {
	mu   sync.Mutex
	slow time.Duration // before each answer
	sent []sent

	configs, scorers, prompts, experiments, items []object

	noCount    bool            // the preview says no number of calls
	noPreview  bool            // the preview fails
	calls      [2]int          // of the task and the judge, instead of one per item
	stillRuns  int             // reads of an experiment before it is done
	leaked     string          // is in the answers and in the judge's reasoning
	scoring    bool            // the answers are there and the judge is not done
	unscored   int             // items whose judge failed
	unanswered int             // items whose task failed
	broken     map[string]bool // paths that answer 500 with errorText
	errorText  string
	playground string
	models     []string // of the provider
}

const (
	providerID, decisionsID    = "7001", "7002"
	datasetID, otherDatasetID  = "7101", "7102"
	folderID                   = "7201"
	flash                      = "ollama/deepseek-v4.1-flash"
	judgeText                  = "Score {{output}} for {{input}}. Answer in JSON with the keys score and reasoning."
	answerWith, answerWithBest = "Answer: {{input}}", "Think first. Then answer: {{input}}"
)

func (s *store) answer(t *testing.T, r *http.Request) (int, string) {
	raw, _ := io.ReadAll(r.Body)
	one := sent{method: r.Method, path: r.URL.EscapedPath(), query: r.URL.RawQuery, body: string(raw)}
	if len(raw) > 0 {
		if err := json.Unmarshal(raw, &one.in); err != nil {
			t.Errorf("%s %s: %v", one.method, one.path, err)
		}
	}
	time.Sleep(s.slow)
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sent = append(s.sent, one)
	code, out := s.reply(one, r)
	if text, ok := out.(string); ok {
		return code, text
	}
	body, err := json.Marshal(out)
	if err != nil {
		t.Error(err)
	}
	return code, string(body)
}

func named(all []object, name any) bool {
	for _, o := range all {
		if o["name"] == name {
			return true
		}
	}
	return false
}

func byID(all []object, id string) object {
	for _, o := range all {
		if o["id"] == id {
			return o
		}
	}
	return nil
}

func (s *store) reply(one sent, r *http.Request) (int, any) {
	path := strings.TrimPrefix(one.path, "/api/default")
	if s.broken[path] {
		return 500, s.errorText
	}
	missing := object{"message": "not found"}
	kind, rest, _ := strings.Cut(strings.TrimPrefix(path, "/"), "/")
	id := func(n int, all []object) string { return fmt.Sprint(n + len(all)) }
	switch one.method + " " + path {
	case "GET /providers":
		return 200, object{"list": []object{{"id": decisionsID, "name": "agentgateway decisions"}, {"id": providerID, "name": "agentgateway", "availableModels": s.models}}}
	case "GET /datasets":
		return 200, object{"list": []object{{"id": otherDatasetID, "name": "viking_search_calls"}, {"id": datasetID, "name": "analyst_items"}}}
	case "GET /api/v2/default/folders/prompts":
		return 200, object{"list": []object{{"folderId": "default", "name": "default"}, {"folderId": folderID, "name": "analyst"}}}
	case "GET /datasets/" + datasetID + "/items":
		return 200, object{"list": s.items[:min(1, len(s.items))], "total": len(s.items)}
	case "GET /datasets/" + datasetID + "/rows":
		return 200, object{"rows": s.items[:min(1, len(s.items))], "snapshotVersion": len(s.items)}
	case "POST /datasets/" + datasetID + "/items":
		s.items = append(s.items, one.in)
		return 200, object{"created": true, "item": one.in}
	case "POST /score_configs":
		if named(s.configs, one.in["name"]) {
			return 409, missing
		}
		one.in["id"], one.in["entityId"] = "1", id(8100, s.configs)
		s.configs = append(s.configs, one.in)
		return 200, one.in
	case "POST /scorers":
		if named(s.scorers, one.in["name"]) {
			return 409, missing
		}
		judge := one.in["scorer"].(object)
		made := object{"name": one.in["name"], "id": id(8200, s.scorers), "scorerType": judge["type"], "params": judge["params"]}
		s.scorers = append(s.scorers, made)
		return 200, object{"id": "1", "entityId": made["id"], "name": made["name"]}
	case "POST /prompts":
		if named(s.prompts, one.in["name"]) {
			return 409, missing
		}
		one.in["id"] = id(8300, s.prompts)
		s.prompts = append(s.prompts, one.in)
		return 200, object{"prompt": object{"entityId": one.in["id"], "latestVersion": 1}}
	case "POST /experiments/preview":
		return s.preview(one.in)
	case "POST /experiments":
		one.in["id"] = id(8400, s.experiments)
		s.experiments = append(s.experiments, one.in)
		return 200, object{"experiment": object{"id": one.in["id"], "executionStatus": "running"}}
	case "GET /experiments":
		return 200, object{"list": s.experiments}
	case "POST /playground/run":
		text, _ := json.Marshal(s.playground)
		return 200, `data: {"type":"rendered","messages":[{"role":"user","content":"rendered"}]}` + "\n\n" +
			`data: {"type":"delta","content":` + string(text) + "}\n\n" + `data: {"type":"done","model":"m"}` + "\n\n"
	}
	if one.method == http.MethodGet {
		switch kind {
		case "scorers":
			if o := byID(s.scorers, rest); o != nil {
				return 200, o
			}
		case "prompts":
			prompt, version, versioned := strings.Cut(rest, "/versions/")
			if o := byID(s.prompts, prompt); o != nil && versioned && version == "1" {
				return 200, object{"version": 1, "config": o["config"], "payload": o["payload"]}
			} else if o != nil && !versioned {
				return 200, object{"entityId": prompt, "latestVersion": 1}
			}
		case "experiments":
			if o := byID(s.experiments, rest); o != nil {
				return 200, s.result(o)
			}
		}
	}
	return 404, missing
}

func (s *store) tagged(experiment object) []object {
	tag := experiment["datasetFilter"].(object)["tags"].([]any)[0]
	var out []object
	for _, item := range s.items {
		if tags, ok := item["tags"].([]any); ok && tags[0] == tag {
			out = append(out, item)
		}
	}
	return out
}

func (s *store) preview(in object) (int, any) {
	task := in["task"].(object)
	if _, ok := task["provider_id"]; ok || task["providerId"] == nil {
		return 422, "missing field `providerId`"
	}
	if s.noPreview {
		return 500, "no preview"
	}
	items := s.tagged(in)
	calls := s.calls
	if calls == [2]int{} {
		calls = [2]int{len(items), len(items) * len(in["scorers"].([]any))}
	}
	if s.noCount {
		return 200, object{"costEstimate": object{"dimensions": []object{{"model": "m"}}}}
	}
	return 200, object{"sampleSlots": items, "costEstimate": object{"dimensions": []object{{"callCount": calls[0]}, {"scorerId": "x", "callCount": calls[1]}}}}
}

// result gives 0.25 to the first experiment and 0.75 to the others.
func (s *store) result(o object) object {
	total := len(s.tagged(o))
	out := object{
		"id": o["id"], "name": o["name"], "executionStatus": "running", "scoringStatus": "pending",
		"taskOutcomes": object{"total": total, "succeeded": 0}, "scoreOutcomes": object{"total": total, "scored": 0},
		"scoreSummaries": []object{{"name": "analyst_relevance", "sampleCount": 1, "value": object{"kind": "numeric", "mean": 0.99}}},
	}
	if s.stillRuns > 0 {
		s.stillRuns--
		return object{"experiment": out}
	}
	if s.scoring {
		out["executionStatus"], out["scoringStatus"] = "completed", "running"
		return object{"experiment": out}
	}
	mean := 0.75
	if o["id"] == "8400" {
		mean = 0.25
	}
	out["executionStatus"], out["scoringStatus"] = "completed", "completed"
	if s.unscored > 0 {
		out["scoringStatus"] = "completed_with_errors"
	}
	if s.unanswered > 0 {
		out["executionStatus"] = "failed"
	}
	out["taskOutcomes"] = object{"total": total, "succeeded": total - s.unanswered}
	var value any = object{"kind": "numeric", "mean": mean}
	if s.unscored == total {
		value = nil
	}
	out["scoreSummaries"] = []object{{"name": "analyst_relevance", "sampleCount": total - s.unscored - s.unanswered, "value": value}}
	out["results"] = []object{{"output": "it is " + s.leaked, "scores": []object{{"value": mean, "reasoning": "it says " + s.leaked}}}}
	return object{"experiment": out, "error": s.leaked}
}

// posts returns the bodies sent to a path.
func (s *store) posts(path string) []object {
	var out []object
	for _, one := range s.sent {
		if one.method == http.MethodPost && one.path == "/api/default"+path {
			out = append(out, one.in)
		}
	}
	return out
}

func calling(name string, args object) string {
	body, _ := json.Marshal(args)
	return testkit.CallTool(name, string(body))
}

var conversations int

// do has the model call the tools in turn in a new conversation, and returns the last
// thing the model was sent.
func (w *world) do(calls ...string) string {
	w.t.Helper()
	w.model = script("Done.", calls...)
	conversations++
	w.ask(fmt.Sprintf("talk-%d", conversations), "Test your first improvement.")
	return w.requests[len(w.requests)-1]
}

// answers returns what the tools answered in a request.
func answers(t *testing.T, request string) []string {
	t.Helper()
	var out []string
	for _, m := range messages(t, request) {
		if m.Role == "tool" {
			out = append(out, m.Content)
		}
	}
	return out
}

func (w *world) one(call string) string {
	w.t.Helper()
	all := answers(w.t, w.do(call))
	return all[len(all)-1]
}

func traceID(n int) string { return fmt.Sprintf("%032x", n+1) }

// calls returns a world in which the trace n holds the input texts[n].
func calls(texts ...string) *world {
	return &world{store: &store{}, rows: func(s search) []row {
		if !strings.Contains(s.sql, " AS input") {
			return []row{fill(s, nil)}
		}
		for n, text := range texts {
			if strings.Contains(s.sql, "'"+traceID(n)+"'") {
				return []row{{"span_id": fmt.Sprint("span-", n), "caller": "hermes", "made_by": "m", "input": text, "output": "an answer"}}
			}
		}
		return nil
	}}
}

func copyAll(tag string, n int) string {
	var traces []string
	for i := range n {
		traces = append(traces, traceID(i))
	}
	return calling("copy_items", object{"trace_ids": traces, "kind": "model_call", "tag": tag})
}

// ready makes a scorer, two prompts and n items with the tag t.
func (w *world) ready(n int) {
	w.t.Helper()
	w.do(
		calling("make_score_config", object{"name": "relevance", "description": "0 is off, 1 is right", "min": 0, "max": 1}),
		calling("make_scorer", object{"name": "relevance", "description": "d", "score_config_id": "8100", "instructions": judgeText, "model": flash}),
		calling("save_prompt", object{"name": "baseline", "prompt": answerWith, "model": flash}),
		calling("save_prompt", object{"name": "candidate", "prompt": answerWithBest, "model": flash}),
	)
	for i := range n {
		w.store.items = append(w.store.items, object{"input": fmt.Sprint("item ", i), "tags": []any{"analyst_t"}})
	}
}

func experimentOn(prompt string) string {
	return calling("run_experiment", object{"name": "run", "prompt_id": prompt, "tag": "t", "scorer_ids": []string{"8200"}})
}
