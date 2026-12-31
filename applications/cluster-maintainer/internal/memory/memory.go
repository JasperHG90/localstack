// Package memory is what an agent learned, kept in an embedded graph database.
package memory

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/cloudwego/eino/components/tool"
	"github.com/cloudwego/eino/components/tool/utils"
	"github.com/cloudwego/eino/schema"
	"github.com/eino-contrib/jsonschema"
	"github.com/google/uuid"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/shown"
)

const (
	maxRemembered   = 3                   // facts one task may save
	maxRecalled     = 8                   // facts one recall returns
	sameFact        = 0.92                // similarity above which two facts about one thing are one fact
	keepSession     = 30 * 24 * time.Hour // as long as OpenObserve keeps the logs
	embedTimeout    = 20 * time.Second
	maxBackfillSize = 32
)

// Graph is the embedded database. Write runs its statements in one transaction.
type Graph interface {
	Write(params map[string]any, statements ...string) error
	Read(query string, params map[string]any, out any) error
	Close() error
}

// Terms put the memory in the words of one agent.
type Terms struct {
	Kinds []string // what a fact may be about, such as job
	// What the model reads about the two tools and the evidence. A comma is fine here.
	Recall, Remember, Evidence string
	Source                     string // what the agent reads and must not copy, such as log
	// OwnEvidence says that evidence is mostly the agent's own words. Then recall counts
	// it as private text only when it copied some, and else always.
	OwnEvidence bool
}

// about returns job:<name> or node:<name> for the kinds job and node.
func (t Terms) about() string {
	var forms []string
	for _, kind := range t.Kinds {
		forms = append(forms, kind+":<name>")
	}
	last := len(forms) - 1
	if last < 1 {
		return strings.Join(forms, "")
	}
	return strings.Join(forms[:last], ", ") + " or " + forms[last]
}

// Memory is what an agent learned, as a graph: a Fact is ABOUT entities (such as a job
// or a node), comes FROM the session that found it, and SUPERSEDES the fact it
// corrects. A corrected fact is closed and never deleted. It also keeps each
// session's messages, so a conversation survives a restart.
type Memory struct {
	Embed func(ctx context.Context, texts []string) ([][]float32, error)
	// Known returns nil when this thing of one of the kinds exists, and else why it is refused.
	Known func(ctx context.Context, kind, name string) error

	Terms Terms

	mu     sync.Mutex
	graph  Graph
	export string
}

// New returns a memory in graph, which writes its facts to the file export too.
func New(graph Graph, export string) *Memory { return &Memory{graph: graph, export: export} }

// Close closes the graph.
func (m *Memory) Close() error { return m.graph.Close() }

// Open opens or creates the graph in dir. Every change to the facts is also
// written to facts.json there, so that they can be read, and moved, without Grafeo.
func Open(dir string) (*Memory, error) {
	g, err := openGraph(filepath.Join(dir, "memory.grafeo"))
	if err != nil {
		return nil, err
	}
	for _, unique := range []string{
		`CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (e:Entity) REQUIRE e.key IS UNIQUE`,
		`CREATE CONSTRAINT fact_id IF NOT EXISTS FOR (f:Fact) REQUIRE f.id IS UNIQUE`,
		`CREATE CONSTRAINT session_key IF NOT EXISTS FOR (s:Session) REQUIRE s.key IS UNIQUE`,
	} {
		if err := g.Read(unique, nil, &[]any{}); err != nil {
			g.Close()
			return nil, err
		}
	}
	return New(g, filepath.Join(dir, "facts.json")), nil
}

// Messages returns the conversation kept under key.
func (m *Memory) Messages(key string) ([]*schema.Message, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	var rows []struct{ Messages string }
	if err := m.graph.Read(`MATCH (s:Session {key: $key}) WHERE s.messages IS NOT NULL RETURN s.messages AS messages`, map[string]any{"key": key}, &rows); err != nil || len(rows) == 0 {
		return nil, err
	}
	var messages []*schema.Message
	return messages, json.Unmarshal([]byte(rows[0].Messages), &messages)
}

// SaveMessages keeps the conversation, and forgets the text of those that are too
// old. Their sessions stay, because facts point at them.
func (m *Memory) SaveMessages(key string, messages []*schema.Message) error {
	body, err := json.Marshal(messages)
	if err != nil {
		return err
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.graph.Write(map[string]any{
		"key": key, "messages": string(body), "now": time.Now().Unix(), "cutoff": time.Now().Add(-keepSession).Unix(),
	},
		`MERGE (s:Session {key: $key}) SET s.messages = $messages, s.updated = $now`,
		`MATCH (s:Session) WHERE s.updated < $cutoff AND s.messages IS NOT NULL SET s.messages = null`)
}

// Fact is one conclusion, as the model and facts.json see it.
type Fact struct {
	ID       string   `json:"id"`
	Text     string   `json:"text"`
	Evidence string   `json:"evidence"`
	Copied   bool     `json:"evidence_holds_copied_text,omitempty"`
	Fix      string   `json:"fix,omitempty"`
	Learned  string   `json:"learned"`
	Closed   string   `json:"closed,omitempty"`
	About    []string `json:"about"`
	Replaced []string `json:"replaced,omitempty"`
}

// facts reads every fact, or only those that still stand.
func (m *Memory) facts(all bool) ([]Fact, error) {
	var facts []Fact
	err := m.graph.Read(`MATCH (f:Fact) WHERE $all OR f.closed IS NULL
		OPTIONAL MATCH (f)-[:ABOUT]->(e:Entity)
		OPTIONAL MATCH (f)-[:SUPERSEDES]->(old:Fact)
		RETURN f.id AS id, f.text AS text, f.evidence AS evidence, f.copied AS evidence_holds_copied_text, f.fix AS fix, f.learned AS learned, f.closed AS closed,
		       collect(DISTINCT e.key) AS about, collect(DISTINCT old.text) AS replaced`, map[string]any{"all": all}, &facts)
	slices.SortFunc(facts, func(a, b Fact) int { return cmp.Or(cmp.Compare(b.Learned, a.Learned), cmp.Compare(a.ID, b.ID)) })
	return facts, err
}

// similar scores the standing facts against a vector. It compares with every one:
// there are few, and an index could not leave out the closed ones first.
func (m *Memory) similar(vector []float32) (map[string]float64, error) {
	var rows []struct {
		ID    string
		Score float64
	}
	err := m.graph.Read(`MATCH (f:Fact) WHERE f.closed IS NULL AND f.embedding IS NOT NULL
		RETURN f.id AS id, cosine_similarity(f.embedding, $vector) AS score`, map[string]any{"vector": vector}, &rows)
	scores := map[string]float64{}
	for _, row := range rows {
		scores[row.ID] = row.Score
	}
	return scores, err
}

// embed returns text's vector, and nil when the embedding model does not answer:
// memory then works on words alone. It also gives a vector to facts saved while the
// model was away.
func (m *Memory) embed(ctx context.Context, text string) []float32 {
	m.mu.Lock()
	var missing []struct{ ID, Text string }
	err := m.graph.Read(fmt.Sprintf(`MATCH (f:Fact) WHERE f.closed IS NULL AND f.embedding IS NULL RETURN f.id AS id, f.text AS text LIMIT %d`, maxBackfillSize), nil, &missing)
	m.mu.Unlock()
	if err != nil {
		slog.Error("memory", "error", err)
	}
	texts := []string{text}
	for _, f := range missing {
		texts = append(texts, f.Text)
	}
	ctx, cancel := context.WithTimeout(ctx, embedTimeout)
	defer cancel()
	vectors, err := m.Embed(ctx, texts)
	if err != nil || len(vectors) != len(texts) {
		slog.Warn("no embeddings, memory uses words only", "error", err)
		return nil
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	for i, f := range missing {
		if err := m.graph.Write(map[string]any{"id": f.ID, "vector": vectors[i+1]}, `MATCH (f:Fact {id: $id}) SET f.embedding = $vector`); err != nil {
			slog.Error("memory", "error", err)
		}
	}
	return vectors[0]
}

// Tools are for an agent that reads private data and holds no way to publish it.
func (m *Memory) Tools() ([]tool.BaseTool, error) {
	terms := utils.WithSchemaModifier(func(field string, _ reflect.Type, _ reflect.StructTag, s *jsonschema.Schema) {
		switch field {
		case "about":
			s.Description = m.Terms.about()
			if s.Type == "array" {
				s.Description = "What it is about. One to five entries. Write each as " + m.Terms.about() + " with its exact name."
			}
		case "evidence":
			s.Description = m.Terms.Evidence + " At most 1000 characters."
		}
	})
	recall, err1 := agent.NewTool("recall", m.Terms.Recall, m.Recall, terms)
	remember, err2 := agent.NewTool("remember", m.Terms.Remember, m.Remember, terms)
	return []tool.BaseTool{recall, remember}, cmp.Or(err1, err2)
}

// Query is what the model asks its memory.
type Query struct {
	Query string `json:"query" jsonschema:"required,description=What you want to know as one sentence"`
	About string `json:"about,omitempty" jsonschema:"description=set from Terms"`
}

var word = regexp.MustCompile(`[\pL\pN][\pL\pN._-]+`)

func words(text string) []string {
	found := word.FindAllString(strings.ToLower(text), -1)
	slices.Sort(found)
	return slices.Compact(found)
}

// names returns the entries without their kinds.
func names(about []string) string {
	var out []string
	for _, entry := range about {
		_, name, _ := strings.Cut(entry, ":")
		out = append(out, name)
	}
	return strings.Join(out, " ")
}

// Recall returns the standing facts that fit the question best.
func (m *Memory) Recall(ctx context.Context, in Query) (any, error) {
	vector := m.embed(ctx, in.Query)
	m.mu.Lock()
	defer m.mu.Unlock()
	facts, err := m.facts(false)
	if err != nil {
		return nil, err
	}
	if in.About != "" {
		facts = slices.DeleteFunc(facts, func(f Fact) bool { return !slices.Contains(f.About, in.About) })
	}
	// Two rankings, by meaning and by shared words, joined by reciprocal rank. Words
	// find the exact names and error codes that vectors blur.
	rank := map[string]float64{}
	add := func(score map[string]float64) {
		ranked := slices.DeleteFunc(slices.Clone(facts), func(f Fact) bool { return score[f.ID] <= 0 })
		slices.SortStableFunc(ranked, func(a, b Fact) int { return cmp.Compare(score[b.ID], score[a.ID]) })
		for i, f := range ranked {
			rank[f.ID] += 1 / float64(60+i)
		}
	}
	shared := map[string]float64{}
	for _, f := range facts {
		have := words(f.Text + " " + f.Evidence + " " + f.Fix + " " + names(f.About))
		for _, w := range words(in.Query) {
			if len(w) > 2 && slices.Contains(have, w) {
				shared[f.ID]++
			}
		}
	}
	add(shared)
	if vector != nil {
		similar, err := m.similar(vector)
		if err != nil {
			return nil, err
		}
		add(similar)
	}
	if in.About == "" {
		facts = slices.DeleteFunc(facts, func(f Fact) bool { return rank[f.ID] == 0 })
	}
	slices.SortStableFunc(facts, func(a, b Fact) int { return cmp.Compare(rank[b.ID], rank[a.ID]) })
	if len(facts) == 0 {
		return "nothing remembered about this", nil
	}
	facts = facts[:min(len(facts), maxRecalled)]
	for _, f := range facts {
		if f.Copied || !m.Terms.OwnEvidence {
			shown.By(ctx).Add(f.Evidence) // the rest is in the agent's own words, see remember
		}
	}
	return facts, nil
}

// Note is one conclusion that the model wants to keep.
type Note struct {
	Text     string   `json:"text" jsonschema:"required,description=The conclusion in one or two sentences that make sense on their own. At most 600 characters."`
	Evidence string   `json:"evidence" jsonschema:"required,description=set from Terms"`
	Fix      string   `json:"fix,omitempty" jsonschema:"description=What solved it. Leave it out if nothing did. At most 600 characters."`
	About    []string `json:"about" jsonschema:"required,description=set from Terms"`
	Replaces string   `json:"replaces,omitempty" jsonschema:"description=id of the fact this corrects"`
}

// Remember saves a conclusion, or lists everything that is wrong with it.
func (m *Memory) Remember(ctx context.Context, in Note) (any, error) {
	task, _ := ctx.Value(taskKey{}).(*Task)
	if task == nil {
		return nil, errors.New("there is no session to remember this for")
	}
	if err := m.problems(ctx, task, in); err != nil {
		return nil, err
	}
	vector := m.embed(ctx, in.Text)
	m.mu.Lock()
	defer m.mu.Unlock()
	if task.saved >= maxRemembered {
		return nil, fmt.Errorf("a task may save %d facts, and this one has", maxRemembered)
	}
	standing, err := m.facts(false)
	if err != nil {
		return nil, err
	}
	if in.Replaces != "" && !slices.ContainsFunc(standing, func(f Fact) bool { return f.ID == in.Replaces }) {
		return nil, errors.New("replaces is not the id of a fact that still stands. Take it from recall")
	}
	if in.Replaces == "" {
		similar := map[string]float64{}
		if vector != nil {
			if similar, err = m.similar(vector); err != nil {
				return nil, err
			}
		}
		for _, f := range standing {
			overlap := slices.ContainsFunc(f.About, func(a string) bool { return slices.Contains(in.About, a) })
			if overlap && (similar[f.ID] > sameFact || strings.EqualFold(f.Text, in.Text)) {
				return nil, fmt.Errorf("fact %s already says nearly this: %q. Pass it as replaces to correct it, or leave it", f.ID, f.Text)
			}
		}
	}
	id := uuid.NewString()[:8]
	now := time.Now().UTC().Format(time.RFC3339Nano)
	params := map[string]any{
		"id": id, "text": in.Text, "evidence": in.Evidence, "copied": task.holds(in.Evidence), "fix": in.Fix, "now": now, "unix": time.Now().Unix(),
		"session": task.session, "about": in.About, "replaces": in.Replaces, "vector": vector,
	}
	statements := []string{
		`MERGE (s:Session {key: $session}) SET s.updated = $unix`,
		`CREATE (:Fact {id: $id, text: $text, evidence: $evidence, copied: $copied, fix: $fix, learned: $now})`,
		`MATCH (f:Fact {id: $id}), (s:Session {key: $session}) CREATE (f)-[:FROM]->(s)`,
		`UNWIND $about AS key MERGE (e:Entity {key: key})`,
		`UNWIND $about AS key MATCH (f:Fact {id: $id}), (e:Entity {key: key}) MERGE (f)-[:ABOUT]->(e)`,
	}
	if vector != nil {
		statements = append(statements, `MATCH (f:Fact {id: $id}) SET f.embedding = $vector`)
	}
	if in.Replaces != "" {
		statements = append(statements, `MATCH (f:Fact {id: $id}), (old:Fact {id: $replaces}) SET old.closed = $now CREATE (f)-[:SUPERSEDES]->(old)`)
	}
	if err := m.graph.Write(params, statements...); err != nil {
		return nil, err
	}
	task.saved++
	if err := m.writeExport(); err != nil {
		slog.Error("memory export", "error", err)
	}
	return "saved as " + id, nil
}

// problems lists everything wrong with the input at once, because each refusal costs
// the model a turn.
func (m *Memory) problems(ctx context.Context, task *Task, in Note) error {
	var found []error
	for _, field := range []struct {
		name, text string
		most       int
		optional   bool
	}{{"text", in.Text, 600, false}, {"evidence", in.Evidence, 1000, false}, {"fix", in.Fix, 600, true}} {
		if field.text == "" && !field.optional {
			found = append(found, fmt.Errorf("%s is missing", field.name))
		}
		if n := utf8.RuneCountInString(field.text); n > field.most {
			found = append(found, fmt.Errorf("%s has %d characters, and %d is the most", field.name, n, field.most))
		}
	}
	if secrets.Found(in.Text + "\n" + in.Evidence + "\n" + in.Fix) {
		found = append(found, errors.New("this holds what looks like a secret. Leave it out"))
	}
	if task.holds(in.Text) || task.holds(in.Fix) {
		found = append(found, fmt.Errorf("text and fix repeat %[1]s text or an earlier message. Say them in other words, and leave the %[1]s line in evidence", m.Terms.Source))
	}
	if n := len(in.About); n == 0 || n > 5 {
		return errors.Join(append(found, fmt.Errorf("about has %d entries, and needs one to five", n))...)
	}
	for _, about := range in.About {
		found = append(found, m.check(ctx, about))
	}
	return errors.Join(found...)
}

// check refuses a name that does not exist, so that a typo or an
// invented name does not become an entity.
func (m *Memory) check(ctx context.Context, about string) error {
	kind, name, _ := strings.Cut(about, ":")
	if name == "" || !slices.Contains(m.Terms.Kinds, kind) {
		return fmt.Errorf("%q must be %s", about, m.Terms.about())
	}
	m.mu.Lock()
	var rows []any
	err := m.graph.Read(`MATCH (e:Entity {key: $key}) RETURN e.key AS key`, map[string]any{"key": about}, &rows)
	m.mu.Unlock()
	if err != nil || len(rows) > 0 {
		return err
	}
	return m.Known(ctx, kind, name)
}

func (m *Memory) writeExport() error {
	facts, err := m.facts(true)
	if err != nil {
		return err
	}
	body, err := json.MarshalIndent(facts, "", "  ")
	if err != nil {
		return err
	}
	if err := os.WriteFile(m.export+".new", body, 0o600); err != nil {
		return err
	}
	return os.Rename(m.export+".new", m.export)
}

type taskKey struct{}

// Begin returns a context in which the tools note what the model is shown, and may
// remember facts for session.
func Begin(ctx context.Context, session string) (context.Context, *Task) {
	task := &Task{session: session}
	return context.WithValue(shown.With(ctx, &task.Shown), taskKey{}, task), task
}

// Task is one run of the agent.
type Task struct {
	session string
	saved   int
	Shown   shown.Text // what the tools returned
	Told    shown.Text // the conversation so far, which may hold private text of an earlier run
}

// holds reports whether text copies what the model was shown or told in this task.
func (t *Task) holds(text string) bool { return t.Shown.CopiedIn(text) || t.Told.CopiedIn(text) }

// Embedder asks an OpenAI-compatible endpoint for vectors.
func Embedder(endpoint api.API, model string) func(context.Context, []string) ([][]float32, error) {
	return func(ctx context.Context, texts []string) ([][]float32, error) {
		body, err := json.Marshal(map[string]any{"model": model, "input": texts})
		if err != nil {
			return nil, err
		}
		var out struct {
			Data []struct {
				Index     int
				Embedding []float32
			}
		}
		if err := endpoint.Post(ctx, "/embeddings", body, http.StatusOK, &out); err != nil {
			return nil, err
		}
		vectors := make([][]float32, len(texts))
		for _, d := range out.Data {
			if d.Index < 0 || d.Index >= len(vectors) || len(d.Embedding) == 0 {
				return nil, errors.New("the embedding model sent an unexpected answer")
			}
			vectors[d.Index] = d.Embedding
		}
		if slices.ContainsFunc(vectors, func(v []float32) bool { return v == nil }) {
			return nil, errors.New("the embedding model left out a text")
		}
		return vectors, nil
	}
}
