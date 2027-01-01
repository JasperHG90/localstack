package analyst

import (
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"regexp"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory/memorytest"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

const (
	reportSecret = "analyst-report-secret"
	reportURL    = "http://hermes.test/webhooks/cluster-analyst"

	knownID   = "4bf92f3577b34da6a3ce929d0e0e4736"
	otherID   = "aaaabbbbccccddddeeeeffff00001111"
	unknownID = "deadbeefdeadbeefdeadbeefdeadbeef"
)

// search is one request to OpenObserve.
type search struct {
	kind, sql        string
	start, end, size int64
}

func (s search) tools() bool { return strings.Contains(s.sql, "= 'execute_tool'") }

// today reports whether the window ends about now, and not a day ago.
func (s search) today() bool { return time.Since(time.UnixMicro(s.end)) < time.Hour }

// world is everything outside the program, without a socket.
type world struct {
	t        *testing.T
	rows     func(search) []row // what OpenObserve answers, else one row that fits
	broken   string             // the body of an HTTP 500 of OpenObserve
	model    func(request string) string
	noScores bool   // OpenObserve refuses to read them
	noModel  string // the body of an HTTP 500 of the model
	hermes   testkit.Hermes
	searches []search
	requests []string // to the model
	reports  []string // the address of each request to Hermes
	store    *store   // OpenObserve, but for its search

	graph   *memorytest.Graph
	facts   *memory.Memory
	env     map[string]string
	analyst *Analyst
	handler http.Handler
}

func says(text string) string {
	content, _ := json.Marshal(text)
	return fmt.Sprintf(`{"role":"assistant","content":%s}`, content)
}

// script answers each run with the calls in turn, and then with text.
func script(text string, calls ...string) func(string) string {
	return func(request string) string {
		_, after, _ := cutLast(request, `"role":"user"`)
		if done := strings.Count(after, `"role":"tool"`); done < len(calls) {
			return calls[done]
		}
		return says(text)
	}
}

func cutLast(text, at string) (string, string, bool) {
	i := strings.LastIndex(text, at)
	if i < 0 {
		return text, "", false
	}
	return text[:i], text[i+len(at):], true
}

func (w *world) start(t *testing.T) *world {
	t.Helper()
	w.t, w.hermes.Secret = t, reportSecret
	if w.store == nil {
		w.store = &store{}
	}
	if w.model == nil {
		w.model = script("Nothing stands out.")
	}
	real := http.DefaultTransport
	http.DefaultTransport = w
	t.Cleanup(func() { http.DefaultTransport = real })
	w.env = map[string]string{
		"LISTEN_ADDR": "127.0.0.1:0", "PUBLIC_URL": "https://gateway.test/a2a/cluster-analyst", "PROXY_SOCKET": "/nonexistent",
		"CALLERS_FILE": testkit.TokenFile(t, testkit.Callers), "MODEL_URL": "http://model.test/v1", "MODEL": "m", "EMBEDDING_MODEL": "e",
		"GATEWAY_TOKEN_FILE": testkit.TokenFile(t, "model-token"), "MEMORY_DIR": t.TempDir(),
		"OPENOBSERVE_URL": "http://openobserve.test/api/default", "OPENOBSERVE_LOGIN_FILE": testkit.TokenFile(t, "user:password"),
		"REPORT_AT": "05:00", "REPORT_URL": reportURL, "REPORT_SECRET_FILE": testkit.TokenFile(t, reportSecret),
	}
	env, err := settings.Load(func(name string) string { return w.env[name] }, Settings)
	if err != nil {
		t.Fatal(err)
	}
	if w.facts == nil {
		w.graph, w.facts = memorytest.New(t)
		w.graph.Unseen = true
	}
	w.restart(env)
	return w
}

// restart makes the program's parts again, on the same folder.
func (w *world) restart(env map[string]string) {
	w.t.Helper()
	var err error
	if w.analyst, err = New(w.t.Context(), env, w.facts); err != nil {
		w.t.Fatal(err)
	}
	if w.handler, err = w.analyst.Handler(env); err != nil {
		w.t.Fatal(err)
	}
}

func (w *world) RoundTrip(r *http.Request) (*http.Response, error) {
	reply := func(code int, body string) (*http.Response, error) {
		return &http.Response{StatusCode: code, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader(body)), Request: r}, nil
	}
	switch r.URL.Host {
	case "hermes.test":
		w.reports = append(w.reports, r.URL.String())
		return w.hermes.RoundTrip(r)
	case "model.test":
		body, _ := io.ReadAll(r.Body)
		if strings.HasSuffix(r.URL.Path, "/embeddings") {
			return reply(http.StatusServiceUnavailable, "away")
		}
		w.requests = append(w.requests, string(body))
		if w.noModel != "" {
			return reply(http.StatusInternalServerError, w.noModel)
		}
		return reply(http.StatusOK, `{"id":"x","object":"chat.completion","model":"m","choices":[{"index":0,"finish_reason":"stop","message":`+w.model(string(body))+`}]}`)
	case "openobserve.test":
		if !strings.HasSuffix(r.URL.Path, "/_search") {
			return reply(w.store.answer(w.t, r))
		}
		var in struct {
			Query struct {
				SQL   string `json:"sql"`
				Start int64  `json:"start_time"`
				End   int64  `json:"end_time"`
				Size  int64  `json:"size"`
			} `json:"query"`
		}
		if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
			return nil, err
		}
		s := search{r.URL.Query().Get("type"), in.Query.SQL, in.Query.Start, in.Query.End, in.Query.Size}
		w.searches = append(w.searches, s)
		if w.broken != "" {
			return reply(http.StatusInternalServerError, w.broken)
		}
		if w.noScores && s.kind == "logs" {
			return reply(http.StatusForbidden, "no access")
		}
		rows := []row{fill(s, nil)}
		if w.rows != nil {
			rows = w.rows(s)
		}
		body, err := json.Marshal(map[string]any{"hits": rows})
		if err != nil {
			return nil, err
		}
		return reply(http.StatusOK, string(body))
	}
	return nil, fmt.Errorf("the program asked %s", r.URL)
}

var texts = map[string]any{
	"caller": "hermes", "agent": "hermes", "tool": "viking_search", "model": "ollama/deepseek-v4.1-flash:1214", "session": "session-1",
	"status": "200", "name": "relevance", "arguments": `{"q":"a"}`, "result": "fine", "trace_id": knownID,
}

// fill returns a row with the columns that the query selects.
func fill(s search, set row) row {
	list, _, _ := strings.Cut(strings.TrimPrefix(s.sql, "SELECT "), " FROM ")
	out := row{}
	depth, from := 0, 0
	for i, c := range list + "," {
		switch {
		case c == '(':
			depth++
		case c == ')':
			depth--
		case c == ',' && depth == 0:
			name := strings.TrimSpace(list[from:i])
			if _, alias, ok := cutLast(name, " AS "); ok {
				name = alias
			}
			from = i + 1
			out[name] = any(7)
			if text, ok := texts[name]; ok {
				out[name] = text
			}
			if value, ok := set[name]; ok {
				out[name] = value
			}
		}
	}
	return out
}

// ask sends the operator's question in a conversation, and returns the whole reply.
func (w *world) ask(conversation, text string) string {
	w.t.Helper()
	quoted, _ := json.Marshal(text)
	params := fmt.Sprintf(`{"message":{"messageId":"m","role":"ROLE_USER","contextId":%q,"parts":[{"text":%s}]}}`, conversation, quoted)
	r := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(`{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":`+params+`}`))
	r.Header = http.Header{"Content-Type": {"application/json"}, "A2a-Version": {"1.0"}, "Authorization": {"Bearer operator-token-0123456789"}}
	out := httptest.NewRecorder()
	w.handler.ServeHTTP(out, r)
	if out.Code != http.StatusOK || !strings.Contains(out.Body.String(), "TASK_STATE_COMPLETED") {
		w.t.Fatalf("%d %s", out.Code, out.Body)
	}
	return out.Body.String()
}

// report runs one daily report, and returns what the operator got.
func (w *world) report() string {
	w.t.Helper()
	before := len(w.hermes.Delivered())
	w.analyst.Report(w.t.Context())
	got := w.hermes.Delivered()
	if len(got) != before+1 {
		w.t.Fatalf("Hermes delivered %d reports, not one", len(got)-before)
	}
	return got[before]
}

type message struct{ Role, Content string }

// messages returns what the model was sent.
func messages(t *testing.T, request string) []message {
	t.Helper()
	var in struct{ Messages []message }
	if err := json.Unmarshal([]byte(request), &in); err != nil {
		t.Fatal(err)
	}
	return in.Messages
}

// read returns the text of every message in the requests.
func read(t *testing.T, requests ...string) string {
	t.Helper()
	var out strings.Builder
	for _, request := range requests {
		for _, m := range messages(t, request) {
			out.WriteString(m.Content + "\n")
		}
	}
	return out.String()
}

var digestLine = regexp.MustCompile(`(?m)^\{"until":.*$`)

// digestIn returns the digest in the first model request of a report, as text and parsed.
func digestIn(t *testing.T, request string) (string, digest) {
	t.Helper()
	for _, m := range messages(t, request) {
		if text := digestLine.FindString(m.Content); m.Role == "user" && text != "" {
			var out digest
			if err := json.Unmarshal([]byte(text), &out); err != nil {
				t.Fatalf("%v in %s", err, text)
			}
			return text, out
		}
	}
	t.Fatal("the model got no digest")
	return "", digest{}
}

func holds(t *testing.T, name, text string, wanted, unwanted []string) {
	t.Helper()
	for _, want := range wanted {
		if !strings.Contains(text, want) {
			t.Errorf("%s: no %q in %q", name, want, text)
		}
	}
	for _, no := range unwanted {
		if strings.Contains(strings.ToLower(text), strings.ToLower(no)) {
			t.Errorf("%s: %q holds %q", name, text, no)
		}
	}
}

// everyTool calls each trace tool twice: for rows and for counts.
func everyTool() []string {
	var out []string
	for name, by := range map[string]string{"model_calls": "caller", "tool_calls": "tool", "scores": "name"} {
		out = append(out, testkit.CallTool(name, `{}`), testkit.CallTool(name, `{"count_by":"`+by+`"}`))
	}
	slices.Sort(out)
	return out
}

func merged(maps_ ...row) row {
	out := row{}
	for _, m := range maps_ {
		maps.Copy(out, m)
	}
	return out
}
