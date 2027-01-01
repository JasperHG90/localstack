package analyst

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"
)

func offered(t *testing.T, request string) []string {
	t.Helper()
	var in struct {
		Tools []struct{ Function struct{ Name string } }
	}
	if err := json.Unmarshal([]byte(request), &in); err != nil {
		t.Fatal(err)
	}
	var out []string
	for _, one := range in.Tools {
		out = append(out, one.Function.Name)
	}
	slices.Sort(out)
	return out
}

func writingCalls() []string {
	return []string{
		calling("make_score_config", object{"name": "a", "description": "d", "min": 0, "max": 1}),
		calling("make_scorer", object{"name": "a", "description": "d", "score_config_id": "8100", "instructions": judgeText, "model": flash}),
		calling("save_prompt", object{"name": "a", "prompt": answerWith, "model": flash}),
		copyAll("t", 1),
		calling("run_experiment", object{"name": "a", "prompt_id": "8300", "tag": "t", "scorer_ids": []string{"8200"}}),
		calling("experiment_results", object{"experiment_id": "8400"}),
		calling("try_prompt", object{"prompt": "Hello", "model": flash}),
	}
}

func TestOnlyAConversationCanWrite(t *testing.T) {
	reading := []string{"model_calls", "recall", "remember", "scores", "tool_calls"}
	writing := []string{"copy_items", "experiment_results", "make_score_config", "make_scorer", "run_experiment", "save_prompt", "try_prompt"}
	for i, call := range writingCalls() {
		w := calls("a question").start(t)
		w.model = script("Nothing stands out.", call)
		w.analyst.Report(t.Context())
		for _, request := range w.requests {
			if got := offered(t, request); !slices.Equal(got, reading) {
				t.Errorf("the report may use %v", got)
			}
		}
		if len(w.store.sent) > 0 {
			t.Errorf("call %d in a report reached OpenObserve: %+v", i, w.store.sent)
		}
	}
	w := calls("a question").start(t)
	w.do(writingCalls()...)
	want := append(slices.Clone(reading), writing...)
	slices.Sort(want)
	if got := offered(t, w.requests[0]); !slices.Equal(got, want) {
		t.Errorf("a conversation may use %v", got)
	}
	if len(w.store.experiments) != 1 || len(w.store.posts("/playground/run")) != 1 {
		t.Errorf("the conversation did not get to run what it made: %v", answers(t, w.requests[len(w.requests)-1]))
	}
}

func TestEveryObjectGetsThePrefix(t *testing.T) {
	w := calls("a question").start(t)
	for i, name := range []string{"relevance", "viking_search_hit", "analyst_mine"} {
		w.do(
			calling("make_score_config", object{"name": name, "description": "d", "min": 0, "max": 1}),
			calling("make_scorer", object{"name": name, "description": "d", "score_config_id": fmt.Sprint(8100 + i), "instructions": judgeText, "model": flash}),
			calling("save_prompt", object{"name": name, "prompt": answerWith, "model": flash}),
			calling("copy_items", object{"trace_ids": []string{traceID(0)}, "kind": "model_call", "tag": name}),
			calling("run_experiment", object{"name": name, "prompt_id": fmt.Sprint(8300 + i), "tag": name, "scorer_ids": []string{fmt.Sprint(8200 + i)}}),
		)
	}
	for _, path := range []string{"/score_configs", "/scorers", "/prompts", "/experiments"} {
		var names []string
		for _, body := range w.store.posts(path) {
			names = append(names, fmt.Sprint(body["name"]))
		}
		if want := []string{"analyst_relevance", "analyst_viking_search_hit", "analyst_mine"}; !slices.Equal(names, want) {
			t.Errorf("%s got the names %v", path, names)
		}
	}
	for _, one := range w.store.sent {
		if one.path == "/api/default/prompts" && (one.query != "folder="+folderID || one.in["folderId"] != folderID) {
			t.Errorf("a prompt went to the folder %q and %v", one.query, one.in["folderId"])
		}
	}
	for _, item := range w.store.items {
		if tag := fmt.Sprint(item["tags"].([]any)[0]); !strings.HasPrefix(tag, "analyst_") {
			t.Errorf("an item has the tag %s", tag)
		}
	}

	before := len(w.store.sent)
	for _, id := range []string{"8200/../../eval_jobs", "8200?x=1", "..", "8200%2F..", "", "a b"} {
		w.do(
			calling("make_scorer", object{"name": "x", "description": "d", "score_config_id": id, "instructions": judgeText, "model": flash}),
			calling("run_experiment", object{"name": "x", "prompt_id": id, "tag": "mine", "scorer_ids": []string{"8200"}}),
			calling("run_experiment", object{"name": "x", "prompt_id": "8300", "tag": "mine", "scorer_ids": []string{id}}),
		)
		if id != "" {
			w.do(calling("experiment_results", object{"experiment_id": id}))
		}
	}
	for _, name := range []string{"", "a/b", "a b", "../x", strings.Repeat("a", 81)} {
		w.do(
			calling("make_score_config", object{"name": name, "description": "d", "min": 0, "max": 1}),
			calling("save_prompt", object{"name": name, "prompt": answerWith, "model": flash}),
		)
	}
	if len(w.store.sent) != before {
		t.Errorf("a made-up id or name reached OpenObserve: %+v", w.store.sent[before:])
	}
	for _, one := range w.store.sent {
		if one.method != http.MethodGet && one.method != http.MethodPost || strings.Contains(one.path, "eval_job") {
			t.Errorf("the program sent %s %s", one.method, one.path)
		}
	}
}

func TestCodeCopiesTheItem(t *testing.T) {
	long := `[{"role":"user","content":"` + strings.Repeat("why does the blue tenant pay twice? ", 3000) + `"}]`
	w := calls(long).start(t)
	got := w.one(copyAll("t", 1))
	holds(t, "the answer", got, []string{`"copied":1`, fmt.Sprintf(`"characters_of_each":[%d]`, len(long))}, []string{"blue tenant"})
	found := w.searches[len(w.searches)-1]
	holds(t, "the model call's query", found.sql, []string{`FROM "default"`, "gen_ai_input_messages AS input", "trace_id = '" + traceID(0) + "'"}, nil)
	got = w.one(calling("copy_items", object{"trace_ids": []string{traceID(0)}, "kind": "tool_call", "tool": "viking'search", "tag": "t"}))
	found = w.searches[len(w.searches)-1]
	holds(t, "the tool call's query", found.sql, []string{`FROM "default"`, "gen_ai_tool_call_arguments AS input", "gen_ai_tool_name = 'viking''search'"}, nil)
	holds(t, "the answer", got, []string{`"copied":1`}, nil)
	if found.kind != "traces" || len(w.store.items) != 2 {
		t.Fatalf("read from %s, %d items", found.kind, len(w.store.items))
	}
	for _, item := range w.store.items {
		if item["input"] != long || item["expectedOutput"] != "an answer" || item["metadata"].(object)["trace_id"] != traceID(0) {
			t.Errorf("the item is not the call: %.300v", item)
		}
	}
	for _, one := range w.store.sent {
		if one.method == http.MethodPost && one.path != "/api/default/datasets/"+datasetID+"/items" {
			t.Errorf("an item went to %s", one.path)
		}
	}

	// The preview holds items, and must stay out of the conversation too.
	w.ready(0)
	w.do(experimentOn("8300"), calling("experiment_results", object{"experiment_id": "8400"}))
	if text := strings.Join(w.requests, ""); strings.Contains(text, "blue tenant") || len(w.store.experiments) != 1 {
		t.Error("the model read a copied item")
	}

	searches, items := len(w.searches), len(w.store.items)
	for _, id := range []string{"x' OR 'a'='a", traceID(0) + "'", strings.ToUpper(knownID), ""} {
		w.do(calling("copy_items", object{"trace_ids": []string{id}, "kind": "model_call", "tag": "t"}))
	}
	if len(w.searches) != searches || len(w.store.items) != items {
		t.Error("a made-up trace id was looked up")
	}
	holds(t, "a trace that is not there", w.one(calling("copy_items", object{"trace_ids": []string{unknownID}, "kind": "model_call", "tag": "t"})), []string{`"copied":0`, unknownID}, nil)

	var schema struct {
		Tools []struct {
			Function struct {
				Name       string
				Parameters struct{ Properties map[string]any }
			}
		}
	}
	if err := json.Unmarshal([]byte(w.requests[0]), &schema); err != nil {
		t.Fatal(err)
	}
	for _, one := range schema.Tools {
		if one.Function.Name != "copy_items" {
			continue
		}
		if _, ok := one.Function.Parameters.Properties["trace_ids"]; !ok || len(one.Function.Parameters.Properties) != 4 {
			t.Errorf("copy_items takes %v", one.Function.Parameters.Properties)
		}
	}
}

func TestAnItemWithASecretIsLeftOut(t *testing.T) {
	token := "ghp_" + a(36)
	for name, text := range map[string]string{
		"near the start": "use " + token + " please", "deep in the text": strings.Repeat("words ", 9000) + token,
		"masked by the gateway": "use <masked> please",
		"another maker's key":   "use sk-" + a(40) + " please",
		"a key cut off":         "-----BEGIN " + "PRIVATE KEY-----\\n" + a(80),
		"a token cut off":       "eyJ" + a(20) + ".eyJ" + a(5),
	} {
		w := calls("a clean question", text).start(t)
		got := w.one(copyAll("t", 2))
		holds(t, name, got, []string{`"copied":1`, `"left_out_because_they_held_a_secret":1`}, nil)
		if len(w.store.items) != 1 || w.store.items[0]["input"] != "a clean question" {
			t.Errorf("%s: the dataset holds %.200v", name, w.store.items)
		}
		for _, one := range w.store.sent {
			if strings.Contains(one.body, token) {
				t.Errorf("%s: the secret went to %s", name, one.path)
			}
		}
		if strings.Contains(strings.Join(w.requests, ""), token) {
			t.Errorf("%s: the model read the secret", name)
		}
	}
	w := calls("a clean question").start(t)
	clean := w.rows
	w.rows = func(s search) []row {
		rows := clean(s)
		if strings.Contains(s.sql, " AS input") {
			rows[0]["output"] = "it is " + token
		}
		return rows
	}
	if w.do(copyAll("t", 1)); len(w.store.items) != 0 {
		t.Error("a secret in the answer went into the dataset")
	}
	w.rows = func(s search) []row {
		rows := clean(s)
		if strings.Contains(s.sql, " AS input") {
			rows[0]["caller"] = token
		}
		return rows
	}
	if w.do(copyAll("t", 1)); len(w.store.items) != 0 {
		t.Error("a secret in the caller's name went into the dataset")
	}
}

func TestTheDatasetStopsAt200Items(t *testing.T) {
	w := calls("one", "two", "three").start(t)
	for range 199 {
		w.store.items = append(w.store.items, object{"input": "x", "tags": []any{"analyst_old"}})
	}
	for _, when := range []string{"at first", "after a restart"} {
		got := w.one(copyAll("new", 3))
		holds(t, when, got, []string{"limit of 200", `"room_left":0`}, nil)
		if len(w.store.items) != 200 {
			t.Fatalf("%s: the dataset holds %d items", when, len(w.store.items))
		}
		w.restart(w.env)
	}
	for _, one := range w.store.sent {
		if one.method == http.MethodGet && strings.HasSuffix(one.path, "/items") && !strings.Contains(one.query, "includeDeleted=true") {
			t.Error("a hidden item is not counted, and its text is still there")
		}
	}
}

// atOnce runs the calls at the same time, past the agent, which could run them in turn.
func atOnce(n int, call func(i int)) {
	var all sync.WaitGroup
	for i := range n {
		all.Go(func() { call(i) })
	}
	all.Wait()
}

func TestOverlappingCallsKeepTheLimits(t *testing.T) {
	w := calls("one", "two", "three", "four").start(t)
	for range 198 {
		w.store.items = append(w.store.items, object{"input": "x", "tags": []any{"analyst_old"}})
	}
	// Long enough that all four would count before one adds.
	w.store.slow = 10 * time.Millisecond
	atOnce(4, func(i int) {
		_, _ = w.analyst.evals.copyItems(t.Context(), copyInput{TraceIDs: []string{traceID(i)}, Kind: "model_call", Tag: "t"})
	})
	if len(w.store.items) != 200 {
		t.Errorf("the dataset holds %d items", len(w.store.items))
	}
	// One round without the lock can pass by luck.
	for range 50 {
		b := newBudget(t.TempDir())
		var started atomic.Int32
		atOnce(40, func(int) {
			if b.spend(10) == nil {
				started.Add(1)
			}
		})
		if got, err := b.since(time.Time{}); err != nil || got != 300 || started.Load() != 30 {
			t.Fatalf("%d calls counted and %d allowed, of 10 calls each: %v", got, started.Load(), err)
		}
	}
}

func TestOnlyOllamaModelsGetTheText(t *testing.T) {
	w := calls().start(t)
	w.ready(2)
	before := len(w.store.sent)
	for _, model := range []string{"gemini/x", "typesafe/x", "local/x", "x/ollama/y", "Ollama/x", "ollama/", " ollama/x", ""} {
		w.do(
			calling("make_scorer", object{"name": "s", "description": "d", "score_config_id": "8100", "instructions": judgeText, "model": model}),
			calling("save_prompt", object{"name": "p", "prompt": answerWith, "model": model}),
			calling("try_prompt", object{"prompt": "Hello", "model": model}),
		)
		if model != "" {
			w.do(calling("run_experiment", object{"name": "x", "prompt_id": "8300", "model": model, "tag": "t", "scorer_ids": []string{"8200"}}))
		}
	}
	for _, one := range w.store.sent[before:] {
		if one.method == http.MethodPost {
			t.Errorf("another model got to %s: %s", one.path, one.body)
		}
	}

	w.store.scorers = append(w.store.scorers,
		object{"id": "9001", "scorerType": "llm_judge", "params": object{"provider_id": decisionsID, "model": flash}},
		object{"id": "9002", "scorerType": "llm_judge", "params": object{"provider_id": providerID, "model": "gemini/x"}},
		object{"id": "9003", "scorerType": "llm_judge", "params": object{"provider_id": providerID}},
		object{"id": "9004", "scorerType": "remote", "params": object{"provider_id": providerID, "model": flash}})
	w.store.prompts = append(w.store.prompts, object{"id": "9101", "config": object{"model": "gemini/x"}}, object{"id": "9102", "config": object{}})
	for _, c := range [][2]string{{"8300", "9001"}, {"8300", "9002"}, {"8300", "9003"}, {"8300", "9004"}, {"9101", "8200"}, {"9102", "8200"}} {
		w.do(calling("run_experiment", object{"name": "x", "prompt_id": c[0], "tag": "t", "scorer_ids": []string{"8200", c[1]}}))
		w.do(calling("run_experiment", object{"name": "x", "prompt_id": c[0], "tag": "t", "model": flash, "scorer_ids": []string{c[1]}}))
	}
	if len(w.store.experiments) != 0 {
		t.Errorf("a stored scorer or prompt took the text elsewhere: %v", w.store.experiments)
	}

	w.do(experimentOn("8300"), calling("run_experiment", object{"name": "y", "prompt_id": "8300", "model": "ollama/clef:27b", "tag": "t", "scorer_ids": []string{"8200"}}))
	var models []string
	for _, x := range w.store.experiments {
		task := x["task"].(object)
		models = append(models, fmt.Sprint(task["paramsOverrides"].(object)["model"]))
		if task["providerId"] != providerID {
			t.Errorf("the task uses the provider %v", task["providerId"])
		}
	}
	if !slices.Equal(models, []string{flash, "ollama/clef:27b"}) {
		t.Errorf("the experiments used %v", models)
	}
	for _, one := range w.store.sent {
		if one.method == http.MethodPost && strings.Contains(one.body, decisionsID) {
			t.Errorf("%s names the decision provider", one.path)
		}
	}
	for _, s := range w.store.posts("/scorers") {
		if params := s["scorer"].(object)["params"].(object); params["provider_id"] != providerID || params["model"] != flash {
			t.Errorf("the judge is %v", params)
		}
	}
}

func TestAModelThatIsNotThereIsNamed(t *testing.T) {
	w := calls().start(t)
	w.ready(1)
	w.store.models = []string{flash, "ollama/clef:27b"}
	before := len(w.store.sent)
	for _, call := range []string{
		calling("make_scorer", object{"name": "s", "description": "d", "score_config_id": "8100", "instructions": judgeText, "model": "ollama/gone"}),
		calling("save_prompt", object{"name": "p", "prompt": answerWith, "model": "ollama/gone"}),
		calling("try_prompt", object{"prompt": "Hello", "model": "ollama/gone"}),
		calling("run_experiment", object{"name": "x", "prompt_id": "8300", "model": "ollama/gone", "tag": "t", "scorer_ids": []string{"8200"}}),
	} {
		holds(t, "the answer", w.one(call), []string{"no such model", flash, "ollama/clef:27b"}, nil)
	}
	for _, one := range w.store.sent[before:] {
		if one.method == http.MethodPost {
			t.Errorf("a model that is not there got to %s", one.path)
		}
	}
}

func TestAnExperimentIsCountedBeforeItRuns(t *testing.T) {
	for name, c := range map[string]struct {
		calls   [2]int
		set     func(*store)
		started int
		says    []string
	}{
		"exactly 100": {calls: [2]int{50, 50}, started: 1},
		"101":         {calls: [2]int{51, 50}, says: []string{"101", "limit is 100"}},
		"no preview":  {set: func(s *store) { s.noPreview = true }, says: []string{"not started"}},
		"no count":    {set: func(s *store) { s.noCount = true }, says: []string{"not started"}},
	} {
		w := calls().start(t)
		w.ready(2)
		w.store.calls = c.calls
		if c.set != nil {
			c.set(w.store)
		}
		holds(t, name, w.one(experimentOn("8300")), c.says, nil)
		if len(w.store.experiments) != c.started {
			t.Errorf("%s: %d experiments started", name, len(w.store.experiments))
		}
		previews, runs := w.store.posts("/experiments/preview"), w.store.posts("/experiments")
		if len(previews) != 1 {
			t.Fatalf("%s: %d previews", name, len(previews))
		}
		for _, run := range runs {
			delete(run, "id")
			counted, _ := json.Marshal(previews[0])
			ran, _ := json.Marshal(run)
			if string(counted) != string(ran) {
				t.Errorf("%s: counted %s and ran %s", name, counted, ran)
			}
		}
	}
	w := calls().start(t)
	w.ready(2)
	w.do(calling("run_experiment", object{"name": "x", "prompt_id": "8300", "tag": "t", "scorer_ids": []string{}}))
	if len(w.store.experiments) != 0 {
		t.Error("an experiment without a scorer started")
	}
}

func TestTheDayLimitSurvivesARestart(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		w := calls().start(t)
		w.ready(1)
		run := func(task, judge int) int {
			before := len(w.store.experiments)
			w.store.calls = [2]int{task, judge}
			w.do(experimentOn("8300"))
			return len(w.store.experiments) - before
		}
		try := func() int {
			before := len(w.store.posts("/playground/run"))
			w.do(calling("try_prompt", object{"prompt": "Hello", "model": flash}))
			return len(w.store.posts("/playground/run")) - before
		}
		if run(50, 50) != 1 || run(80, 40) != 0 || run(50, 50) != 1 {
			t.Fatal("two experiments of 100 calls must run, and one of 120 not")
		}
		w.restart(w.env)
		if run(50, 50) != 1 {
			t.Error("the refused experiment used up a part of the day")
		}
		if try() != 0 || run(1, 1) != 0 {
			t.Error("the day went over 300 calls")
		}
		time.Sleep(2 * day)
		if run(50, 50) != 1 || run(50, 50) != 1 || run(50, 49) != 1 || try() != 1 {
			t.Error("a day of exactly 300 calls was refused")
		}
		w.restart(w.env)
		if try() != 0 || run(1, 1) != 0 {
			t.Error("a restart made room")
		}
		time.Sleep(2 * day)
		if run(1, 1) != 1 {
			t.Error("a new day has no room")
		}
		if err := os.WriteFile(filepath.Join(w.env["MEMORY_DIR"], "model-calls.json"), []byte("[{"), 0o600); err != nil {
			t.Fatal(err)
		}
		if try() != 0 || run(1, 1) != 0 {
			t.Error("a count that cannot be read passed for zero")
		}
	})
}

func TestTheOperatorGetsTheMeasuredScores(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		w := calls("one", "two", "three").start(t)
		w.ready(0)
		w.store.stillRuns = 2
		got := answers(t, w.do(
			copyAll("t", 3), experimentOn("8300"), experimentOn("8301"),
			calling("experiment_results", object{"experiment_id": "8400"}), calling("experiment_results", object{"experiment_id": "8401"}),
		))
		holds(t, "the baseline starts", got[1], []string{`"experiment_id":"8400"`, `"model_calls":6`}, nil)
		holds(t, "the baseline", got[3], []string{`"8400"`, `"state":"ended: answers completed, scoring completed"`, `"mean":0.25`, `"items_scored":3`, `"items_without_score":0`}, []string{"0.99"})
		holds(t, "the candidate", got[4], []string{`"8401"`, `"mean":0.75`, `"items_scored":3`}, nil)

		w.store.stillRuns = 1000
		holds(t, "a run that goes on", w.one(calling("experiment_results", object{"experiment_id": "8400"})), []string{"still running"}, []string{"0.99", "mean"})
		w.store.stillRuns, w.store.scoring = 0, true
		holds(t, "a run that is being scored", w.one(calling("experiment_results", object{"experiment_id": "8400"})), []string{"still running"}, []string{"0.99", "mean"})
		w.store.scoring, w.store.unanswered = false, 1
		holds(t, "a run with a failed answer", w.one(calling("experiment_results", object{"experiment_id": "8400"})), []string{"answers failed", `"items_answered":2`, `"mean":0.25`, `"items_without_score":1`}, nil)
		w.store.unanswered, w.store.unscored = 0, 3
		holds(t, "a run without a score", w.one(calling("experiment_results", object{"experiment_id": "8400"})), []string{`"mean":null`, `"items_scored":0`, `"items_without_score":3`}, nil)
		w.store.unscored = 1
		holds(t, "a run with a gap", w.one(calling("experiment_results", object{"experiment_id": "8400"})), []string{`"items":3`, `"items_scored":2`, `"items_without_score":1`}, nil)

		w.store.experiments = append(w.store.experiments, object{"id": "9400", "name": "of_the_operator"})
		holds(t, "the latest", w.one(calling("experiment_results", object{})), []string{"8400", "8401"}, []string{"9400"})
	})
}

func TestExperimentTextIsMasked(t *testing.T) {
	token := "ghp_" + a(36)
	w := calls("a question").start(t)
	w.store.playground = "the key is " + token
	holds(t, "the playground", w.one(calling("try_prompt", object{"prompt": "Hello", "model": flash})), []string{"the key is <masked>"}, nil)
	w.ready(1)
	w.store.leaked = token
	w.do(experimentOn("8300"))
	w.store.experiments[0]["name"] = "analyst_" + token
	w.do(calling("experiment_results", object{"experiment_id": "8400"}), calling("experiment_results", object{}))
	// The token is cut in two by the client, which keeps 300 characters of an error.
	w.store.errorText = strings.Repeat("x", 280) + token
	w.store.broken = map[string]bool{}
	for _, path := range []string{"/score_configs", "/scorers", "/prompts", "/datasets/" + datasetID + "/items", "/experiments/preview", "/experiments", "/experiments/8400", "/playground/run"} {
		w.store.broken[path] = true
		w.do(writingCalls()...)
		delete(w.store.broken, path)
	}
	if text := strings.Join(w.requests, ""); strings.Contains(text, token[:12]) {
		t.Error("the model read the secret")
	}
}

func TestTheDigestCountsItsOwnExperiments(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		w := calls().start(t)
		w.rows = func(s search) []row {
			if strings.Contains(s.sql, "gateway_caller AS caller, count(*)") {
				return []row{fill(s, row{"caller": "openobserve", "calls": 50})}
			}
			return []row{fill(s, nil)}
		}
		w.ready(1)
		report := time.Now().UTC().Truncate(day).Add(3*day + 5*time.Hour)
		for _, c := range []struct {
			ago   time.Duration
			calls int
		}{{30 * time.Hour, 4}, {10 * time.Hour, 6}} {
			time.Sleep(time.Until(report.Add(-c.ago)))
			w.store.calls = [2]int{c.calls / 2, c.calls / 2}
			w.do(experimentOn("8300"))
		}
		time.Sleep(time.Until(report))
		w.requests, w.model = nil, script("Nothing stands out.")
		w.report()
		text, got := digestIn(t, w.requests[0])
		if got.OwnCalls == nil || *got.OwnCalls != 6 {
			t.Errorf("the digest does not give 6 calls: %s", text)
		}
		if got.Today.Callers[0]["caller"] != "openobserve" || got.Today.Callers[0]["calls"] != 50.0 {
			t.Errorf("the count of openobserve changed: %v", got.Today.Callers)
		}

		if err := os.WriteFile(filepath.Join(w.env["MEMORY_DIR"], "model-calls.json"), []byte("[{"), 0o600); err != nil {
			t.Fatal(err)
		}
		w.requests = nil
		w.report()
		if _, got := digestIn(t, w.requests[0]); got.OwnCalls != nil {
			t.Errorf("a count that cannot be read is given as %d", *got.OwnCalls)
		}
	})
}

func TestTheAnalystSaysWhatItCanMake(t *testing.T) {
	text, err := json.Marshal(card("https://gateway.test"))
	if err != nil {
		t.Fatal(err)
	}
	holds(t, "the card", string(text), []string{"experiment", "When you ask"}, []string{"Changes nothing"})
	w := (&world{}).start(t)
	w.do()
	talk := messages(t, w.requests[0])[0]
	holds(t, "a conversation", talk.Content, []string{"only when the operator's own message asks", "stay for good"}, []string{"you can only read"})
	w.requests = nil
	w.report()
	all := read(t, w.requests[0])
	holds(t, "the report", all, []string{"You may propose one experiment", "how many model calls it takes", "Only the operator starts one", "can only read"}, []string{"In this conversation"})
}
