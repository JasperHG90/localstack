package analyst

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func remembering(text, evidence, fix, about string) string {
	args, _ := json.Marshal(memory.Note{Text: text, Evidence: evidence, Fix: fix, About: []string{about}})
	return testkit.CallTool("remember", string(args))
}

func TestTheOperatorsChoiceIsRemembered(t *testing.T) {
	w := (&world{model: script("Stop the repeated search after two empty answers. Give the nightly job a new token.")}).start(t)
	w.report()
	const words = "I took your advice to stop the repeated search after two empty answers, but no new token for the nightly job please"
	w.model = script("Noted.",
		remembering("The operator took the advice to stop the repeated search after two empty answers.", words, "", "agent:hermes"),
		remembering("The operator refused a new token for the nightly job please note.", words, "", "agent:hermes"))
	w.ask("one", words)
	if len(w.graph.Facts) != 2 {
		t.Fatalf("saved %+v, and the model was told %s", w.graph.Facts, w.requests[len(w.requests)-1])
	}
	w.model = script("Yes.", testkit.CallTool("recall", `{"query":"what did the operator decide?","about":"agent:hermes"}`))
	w.ask("two", "what did I decide?")
	holds(t, "recall", w.requests[len(w.requests)-1], []string{"The operator took the advice", "The operator refused a new token", words}, nil)
}

func TestTheAnalystCannotRememberTraceText(t *testing.T) {
	const line = "the disk of tenant green ran full"
	token := "ghp_" + strings.Repeat("a1", 20)
	look := testkit.CallTool("tool_calls", `{}`)
	start := func() *world {
		return (&world{rows: func(s search) []row { return []row{fill(s, row{"result": "error: " + line + " at noon"})} }}).start(t)
	}
	copied := []string{remembering("It says "+line+".", "x", "", "agent:hermes"), remembering("It fails.", "x", "Clean "+line+".", "agent:hermes")}
	for _, call := range copied {
		w := start()
		w.model = script("Done.", look, call)
		w.ask("one", "why?")
		holds(t, "in one task", w.requests[len(w.requests)-1], []string{"repeat trace text"}, nil)

		later := start()
		later.model = script("The tool said: error: "+line+" at noon.", look)
		later.ask("one", "why?")
		later.model = script("Done.", call)
		later.ask("one", "save that")
		holds(t, "in a later task", later.requests[len(later.requests)-1], []string{"repeat trace text"}, nil)
		if len(w.graph.Facts)+len(later.graph.Facts) != 0 {
			t.Errorf("saved %+v and %+v", w.graph.Facts, later.graph.Facts)
		}
	}
	for _, call := range []string{
		remembering(token, "x", "", "agent:hermes"), remembering("x", token, "", "agent:hermes"), remembering("x", "x", token, "agent:hermes"),
	} {
		w := start()
		w.model = script("Done.", call)
		w.ask("one", "save that")
		if len(w.graph.Facts) != 0 {
			t.Errorf("saved a secret: %+v", w.graph.Facts)
		}
	}
	w := start()
	w.model = script("Done.", look, remembering("It fails for lack of room.", line, "", "agent:hermes"))
	w.ask("one", "save that")
	if len(w.graph.Facts) != 1 {
		t.Errorf("refused a fact in its own words: %s", w.requests[len(w.requests)-1])
	}
}

func TestTheAnalystsKindsAreCheckedInTheTraces(t *testing.T) {
	names := map[string][]string{"gateway_caller": {"hermes"}, "gen_ai_agent_name": {"hermes"}, "gen_ai_tool_name": {"viking_search"}, "gen_ai_request_model": {"ollama/deepseek-v4.1-flash:1214"}}
	w := (&world{rows: func(s search) []row {
		for column, known := range names {
			for _, name := range known {
				if strings.HasSuffix(s.sql, column+" = '"+name+"'") {
					return []row{fill(s, nil)}
				}
			}
		}
		return []row{}
	}}).start(t)
	save := func(about string) string {
		t.Helper()
		before := len(w.graph.Facts)
		ctx, _ := memory.Begin(t.Context(), "s")
		_, err := w.facts.Remember(ctx, memory.Note{Text: "About " + about, Evidence: "x", About: []string{about}})
		if saved := len(w.graph.Facts) > before; saved != (err == nil) {
			t.Errorf("%s: saved is %v, and the answer is %v", about, saved, err)
		}
		if err != nil {
			return err.Error()
		}
		return ""
	}
	for _, about := range []string{"agent:hermes", "tool:viking_search", "model:ollama/deepseek-v4.1-flash:1214"} {
		if refusal := save(about); refusal != "" {
			t.Errorf("%s was refused: %s", about, refusal)
		}
	}
	for _, about := range []string{"agent:typo", "tool:typo", "model:typo"} {
		holds(t, about, save(about), []string{about, "may not exist"}, nil)
	}
	for _, about := range []string{"job:web", "node:radxa"} {
		holds(t, about, save(about), []string{"must be agent:<name>, tool:<name> or model:<name>"}, nil)
	}
	w.searches = nil
	save(`agent:x' OR 'a'='a`)
	if len(w.searches) == 0 {
		t.Error("a name with a quote was not looked up")
	}
	for _, s := range w.searches {
		if !strings.HasSuffix(s.sql, ` = 'x'' OR ''a''=''a'`) {
			t.Errorf("not one literal: %s", s.sql)
		}
	}
	w.broken = "marker-7781"
	holds(t, "no answer", save("agent:other"), []string{"could not check that agent:other exists"}, []string{"marker", "may not exist"})
}

func TestTheAnalystsMemorySchema(t *testing.T) {
	w := (&world{}).start(t)
	tools, err := w.facts.Tools()
	if err != nil {
		t.Fatal(err)
	}
	for _, tool := range tools {
		info, err := tool.Info(t.Context())
		if err != nil {
			t.Fatal(err)
		}
		parameters, err := info.ToJSONSchema()
		if err != nil {
			t.Fatal(err)
		}
		body, _ := json.Marshal(parameters)
		var schema struct {
			Properties map[string]struct{ Description string }
		}
		if err := json.Unmarshal(body, &schema); err != nil {
			t.Fatal(err)
		}
		holds(t, info.Name+" about", schema.Properties["about"].Description, []string{"agent:<name>", "tool:<name>", "model:<name>"}, nil)
		holds(t, info.Name, info.Desc+string(body), nil, []string{"job:", "node:", "set from Terms"})
		if info.Name == "remember" {
			holds(t, "evidence", schema.Properties["evidence"].Description, []string{"the operator's own words", "1000 characters"}, nil)
			holds(t, "remember", info.Desc, []string{"an improvement that the operator took or refused"}, nil)
		}
	}
}
