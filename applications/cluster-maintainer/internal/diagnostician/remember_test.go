package diagnostician

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory/memorytest"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/shown"
)

// places is a cluster in which each place knows its own names, or fails with a body.
type places struct {
	nomad []string // jobs in Nomad's list
	logs  []string // jobs and hosts with a log line
	line  string   // that log line
	up    []string // selectors of the metric up that match a series
	value string   // the value of those series
	down  map[string]string

	paths, queries []string
	graph          *memorytest.Graph
	memory         *memory.Memory
	cluster        *Cluster
}

func (p *places) start(t *testing.T) *places {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p.paths = append(p.paths, r.URL.Path)
		place, body := "nomad", any(nil)
		switch {
		case strings.HasSuffix(r.URL.Path, "/_search"):
			place = "logs"
			sent, _ := io.ReadAll(r.Body)
			hits := []any{}
			for _, name := range p.logs {
				if strings.Contains(string(sent), "'"+name+"'") {
					hits = append(hits, map[string]any{"body": p.line})
				}
			}
			body = map[string]any{"hits": hits}
		case strings.HasSuffix(r.URL.Path, "/query"):
			place = "up"
			query := r.URL.Query().Get("query")
			p.queries = append(p.queries, query)
			series := []any{}
			if slices.Contains(p.up, query) {
				series = append(series, map[string]any{"metric": map[string]string{}, "value": []any{1, p.value}})
			}
			body = map[string]any{"data": map[string]any{"result": series}}
		case r.URL.Path == "/v1/jobs":
			jobs := []any{}
			for _, name := range p.nomad {
				jobs = append(jobs, map[string]string{"Name": name})
			}
			body = jobs
		}
		if text, down := p.down[place]; down || body == nil {
			http.Error(w, text, http.StatusInternalServerError)
			return
		}
		json.NewEncoder(w).Encode(body)
	}))
	t.Cleanup(srv.Close)
	client := &http.Client{Timeout: 5 * time.Second}
	nomad := api.New(srv.URL, client)
	p.cluster = &Cluster{OpenObserve: api.New(srv.URL, client), Nomad: &nomad}
	p.graph, p.memory = memorytest.New(t)
	p.graph.Unseen = true
	p.memory.Terms, p.memory.Known = Terms, p.cluster.Known
	p.memory.Embed = func(context.Context, []string) ([][]float32, error) { return nil, errors.New("away") }
	return p
}

func newTask() context.Context {
	ctx, _ := memory.Begin(context.Background(), "s")
	return ctx
}

func about(names ...string) memory.Note {
	return memory.Note{Text: "It is fine.", Evidence: "seen", About: names}
}

// remember returns the refusal, and "" when the fact was saved.
func (p *places) remember(t *testing.T, ctx context.Context, in memory.Note) string {
	t.Helper()
	before := len(p.graph.Facts)
	_, err := p.memory.Remember(ctx, in)
	if saved := len(p.graph.Facts) > before; saved != (err == nil) {
		t.Errorf("%v: saved is %v, and the answer is %v", in.About, saved, err)
	}
	if err != nil {
		return err.Error()
	}
	return ""
}

func (p *places) saves(t *testing.T, names ...string) {
	t.Helper()
	for _, name := range names {
		if refusal := p.remember(t, newTask(), about(name)); refusal != "" {
			t.Errorf("%s was refused: %s", name, refusal)
		}
	}
}

func (p *places) refuses(t *testing.T, name string, wanted, unwanted []string) {
	t.Helper()
	refusal := p.remember(t, newTask(), about(name))
	if refusal == "" {
		t.Errorf("%s was saved", name)
	}
	holds(t, name, refusal, wanted, unwanted)
}

func TestAPeriodicJobIsKnownByItsParentName(t *testing.T) {
	p := (&places{nomad: []string{"backup-postgres", "backup-postgres/periodic-1766570400"}}).start(t)
	p.saves(t, "job:backup-postgres")
	p.refuses(t, "job:backup", []string{"may not exist"}, nil)
	for _, path := range p.paths {
		if strings.HasPrefix(path, "/v1/job/") {
			t.Errorf("read %s, whose spec may hold secrets", path)
		}
	}
}

func TestARunningJobWithoutLogsIsKnown(t *testing.T) {
	(&places{nomad: []string{"ov-dash"}}).start(t).saves(t, "job:ov-dash")
}

func TestANodeSeenOnlyInUpIsKnown(t *testing.T) {
	for _, value := range []string{"1", "0"} {
		p := (&places{up: []string{`up{job="node",instance="orange-pi-rv2"}`, `up{job="postgres",instance="pg-exporter"}`}, value: value}).start(t)
		p.saves(t, "node:orange-pi-rv2")
		p.refuses(t, "node:pg-exporter", []string{"may not exist"}, nil)
	}
}

func TestAMetricsJobIsKnown(t *testing.T) {
	(&places{nomad: []string{"web"}, up: []string{`up{job="cluster_maintainer"}`}, value: "1"}).start(t).saves(t, "job:cluster_maintainer")
}

func TestAnUnknownNameIsRefusedWithWhereItLooked(t *testing.T) {
	p := (&places{nomad: []string{"web"}}).start(t)
	p.refuses(t, "job:typo", []string{"job:typo", "may not exist", "Nomad", "logs", "metric up"}, nil)
	p.refuses(t, "node:typo", []string{"node:typo", "may not exist", "logs", "metric up"}, []string{"Nomad"})
}

func TestASourceThatIsDownDoesNotDecide(t *testing.T) {
	all := func() *places {
		return &places{nomad: []string{"web"}, logs: []string{"web", "radxa"}, up: []string{`up{job="web"}`, `up{job="node",instance="radxa"}`}, value: "1"}
	}
	for kind, sources := range map[string][]string{"job": {"nomad", "logs", "up"}, "node": {"logs", "up"}} {
		name := map[string]string{"job": "job:web", "node": "node:radxa"}[kind]
		for _, down := range sources {
			for _, knows := range sources {
				if knows == down {
					continue
				}
				p := all()
				if knows != "nomad" {
					p.nomad = nil
				}
				if knows != "logs" {
					p.logs = nil
				}
				if knows != "up" {
					p.up = nil
				}
				p.down = map[string]string{down: "down"}
				p.start(t).saves(t, name)
			}
			p := (&places{down: map[string]string{down: "down"}}).start(t)
			p.refuses(t, kind+":typo", []string{"may not exist"}, []string{"could not check"})
		}
	}
}

func TestNoSourceAnsweringIsAnError(t *testing.T) {
	const body = "the disk of tenant blue ran full"
	p := (&places{down: map[string]string{"nomad": body, "logs": body, "up": body}}).start(t)
	ctx := newTask()
	refusal := p.remember(t, ctx, about("job:web"))
	holds(t, "all down", refusal, []string{"could not check", "job:web", body}, []string{"may not exist"})
	p.down, p.nomad = nil, []string{"web"}
	copied := about("job:web")
	copied.Text = "It says " + body + " again."
	holds(t, "a copy of the error", p.remember(t, ctx, copied), []string{"repeat log text"}, nil)
}

func TestKnownWorksWithoutNomad(t *testing.T) {
	p := (&places{logs: []string{"web"}, up: []string{`up{job="metrics"}`}, value: "1"}).start(t)
	p.cluster.Nomad = nil
	p.saves(t, "job:web", "job:metrics")
	p.refuses(t, "job:typo", []string{"may not exist", "logs", "metric up"}, []string{"Nomad"})
}

func TestANameCannotChangeTheMetricsQuery(t *testing.T) {
	const literal = `("(?:[^"\\]|\\.)*")`
	for kind, shape := range map[string]*regexp.Regexp{
		"job":  regexp.MustCompile(`^up\{job=` + literal + `\}$`),
		"node": regexp.MustCompile(`^up\{job="node",instance=` + literal + `\}$`),
	} {
		for _, name := range []string{`x"} or up{job="node`, `x\`, `x\" or up`} {
			p := (&places{}).start(t)
			p.refuses(t, kind+":"+name, []string{"may not exist"}, nil)
			if len(p.queries) != 1 {
				t.Fatalf("%s %s: asked %q", kind, name, p.queries)
			}
			found := shape.FindStringSubmatch(p.queries[0])
			if found == nil {
				t.Errorf("%s %s changed the query: %s", kind, name, p.queries[0])
				continue
			}
			if got, err := strconv.Unquote(found[1]); err != nil || got != name {
				t.Errorf("%s %s is %q in the query, %v", kind, name, got, err)
			}
		}
	}
}

func TestALookupIsNotShownText(t *testing.T) {
	const line, failure = "the disk of tenant blue ran full", "a proxy between us gave up waiting"
	p := (&places{logs: []string{"web"}, line: line, down: map[string]string{"nomad": failure}}).start(t)
	ctx := newTask()
	for _, text := range []string{"It is fine.", "It says " + line + ".", "It says " + failure + "."} {
		in := about("job:web")
		in.Text = text
		if refusal := p.remember(t, ctx, in); refusal != "" {
			t.Errorf("%q was refused: %s", text, refusal)
		}
	}
	ctx = newTask()
	if _, err := p.cluster.searchLogs(ctx, logsInput{Stream: "nomad", NomadJob: "web"}); err != nil {
		t.Fatal(err)
	}
	in := about("job:web")
	in.Text = "It says " + line + "."
	holds(t, "a line the model searched for", p.remember(t, ctx, in), []string{"repeat log text"}, nil)
}

func TestTheSchemaStatesEveryLimit(t *testing.T) {
	_, facts := memorytest.New(t)
	facts.Terms = Terms
	tools, err := facts.Tools()
	if err != nil {
		t.Fatal(err)
	}
	info, err := tools[1].Info(context.Background())
	if err != nil || info.Name != "remember" {
		t.Fatal(info, err)
	}
	holds(t, "the tool", info.Desc, []string{"three facts", "must not copy log text or an earlier message"}, nil)
	parameters, err := info.ToJSONSchema()
	if err != nil {
		t.Fatal(err)
	}
	body, err := json.Marshal(parameters)
	if err != nil {
		t.Fatal(err)
	}
	var schema struct {
		Properties map[string]struct{ Description string }
	}
	if err := json.Unmarshal(body, &schema); err != nil {
		t.Fatal(err)
	}
	for field, wanted := range map[string][]string{
		"text": {"600", "characters"}, "fix": {"600", "characters"}, "evidence": {"1000", "characters"},
		"about": {"job:<name>", "node:<name>", "five"},
	} {
		holds(t, field, schema.Properties[field].Description, wanted, nil)
	}
}

func TestOneRefusalListsEveryProblem(t *testing.T) {
	const line = "the disk of tenant blue ran full"
	p := (&places{}).start(t)
	ctx := newTask()
	shown.By(ctx).Add(line)
	refusal := p.remember(t, ctx, memory.Note{
		Text: line + strings.Repeat("a", 601-len(line)), Evidence: strings.Repeat("a", 1001), About: []string{"job:typo", "node:typo", "web"},
	})
	holds(t, "everything", refusal, []string{"text has 601", "evidence has 1001", "repeat log text", "job:typo", "node:typo", `"web" must be`}, nil)
	refusal = p.remember(t, newTask(), memory.Note{Text: "x", Fix: strings.Repeat("a", 601), About: []string{"job:typo"}})
	holds(t, "no evidence", refusal, []string{"evidence is missing", "fix has 601"}, nil)
}

func TestLimitsCountCharacters(t *testing.T) {
	p := (&places{nomad: []string{"web"}}).start(t)
	input := func(text, evidence, fix int) memory.Note {
		return memory.Note{Text: strings.Repeat("é", text), Evidence: strings.Repeat("é", evidence), Fix: strings.Repeat("é", fix), About: []string{"job:web"}}
	}
	if refusal := p.remember(t, newTask(), input(600, 1000, 600)); refusal != "" {
		t.Error(refusal)
	}
	for want, in := range map[string]memory.Note{
		"text has 601": input(601, 1, 1), "evidence has 1001": input(1, 1001, 1), "fix has 601": input(1, 1, 601),
	} {
		holds(t, want, p.remember(t, newTask(), in), []string{want}, nil)
	}
}

func TestSecretsAndCopiesAreRefusedAmongOtherProblems(t *testing.T) {
	const line = "the disk of tenant blue ran full"
	token := "ghp_" + strings.Repeat("a1", 20)
	for name, c := range map[string]struct {
		in   memory.Note
		want string
	}{
		"a secret in text":     {memory.Note{Text: token, Evidence: "x"}, "secret"},
		"a secret in evidence": {memory.Note{Text: "x", Evidence: token}, "secret"},
		"a secret in fix":      {memory.Note{Text: "x", Evidence: "x", Fix: token}, "secret"},
		"a copy in text":       {memory.Note{Text: line, Evidence: "x"}, "repeat log text"},
		"a copy in fix":        {memory.Note{Text: "x", Evidence: "x", Fix: line}, "repeat log text"},
	} {
		p, ctx := (&places{}).start(t), newTask()
		shown.By(ctx).Add(line)
		c.in.About = []string{"job:typo"}
		holds(t, name, p.remember(t, ctx, c.in), []string{c.want, "job:typo"}, []string{token})
	}
}

func TestTooManyEntriesAreNotLookedUp(t *testing.T) {
	p := (&places{}).start(t)
	var names []string
	for i := range 6 {
		names = append(names, fmt.Sprintf("job:n%d", i))
	}
	holds(t, "six entries", p.remember(t, newTask(), about(names...)), []string{"about has 6"}, nil)
	if len(p.paths) != 0 {
		t.Errorf("looked up %v", p.paths)
	}
}

func TestTheDiagnosticianKeepsItsOwnKinds(t *testing.T) {
	p := (&places{nomad: []string{"web"}, logs: []string{"hermes", "viking_search", "x"}}).start(t)
	p.saves(t, "job:web")
	for _, name := range []string{"agent:hermes", "tool:viking_search", "model:x"} {
		p.refuses(t, name, []string{"must be job:<name> or node:<name>"}, nil)
	}
}
