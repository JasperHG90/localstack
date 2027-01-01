package analyst

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"io/fs"
	"log/slog"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"

	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/report"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/shown"
)

const (
	keptReports = 14
	maxReport   = 8000 // characters

	noDigest = "There is no report on the AI traces today, because they could not be read. The cause is in the log of " + Name + "."
	noAnswer = "There is no report on the AI traces today, because the run failed before it reached an answer. The cause is in the log of " + Name + "."
	withheld = "A part is withheld, because it repeats private text or holds a secret. The log of " + Name + " says when."
)

const task = `Report on the AI traces of the last 24 hours. The digest below was made by code.
Give at most 6 findings, the most useful first: calls that fail, tools that fail often and why, slow or costly sessions, repeated calls, and changes since yesterday.
Each finding is one paragraph: a short title, what happens with its numbers, the likely cause, one concrete improvement, and one trace_id copied from the digest. Put an empty line between findings.
Leave out a finding without numbers, and say when the evidence is thin. Use plain text without markup, and under 500 words in all.
You may propose one experiment that would test an improvement: which prompt or model against which, on how many items, and how many model calls it takes. That is one call per item for the prompt and one per item for each scorer, for each of the two runs. You cannot start it. Only the operator starts one, by asking you.
Call recall for the agents and tools you want to report on: the operator may have refused an improvement, or it may be normal.
`

const again = `
These are the reports you sent before, oldest first. Report one of their findings again only when its numbers changed, and then say how.
`

// Report sends the operator what the last 24 hours of traces show. It always sends
// something, so that silence means that the program itself is down.
func (a *Analyst) Report(ctx context.Context) {
	at := time.Now().UTC()
	start := time.Now()
	text, err := a.findings(ctx)
	slog.Info("report made", "seconds", time.Since(start).Seconds(), "error", err)
	switch {
	case errors.Is(err, errNoDigest):
		a.sender.Send(ctx, noDigest)
	case err != nil:
		a.sender.Send(ctx, noAnswer)
	case a.sender.Send(ctx, "AI traces, 24 hours to "+at.Format("2006-01-02 15:04")+" UTC\n\n"+text):
		if err := a.sent.add(sentReport{at.Format("2006-01-02"), text}); err != nil {
			slog.Error("report not kept", "error", err)
		}
	}
}

var errNoDigest = errors.New("no digest")

func (a *Analyst) findings(ctx context.Context) (string, error) {
	ctx, cancel := context.WithTimeout(ctx, server.RunTimeout)
	defer cancel()
	session := Name + "/report/" + rand.Text()
	ctx, run := memory.Begin(api.WithSession(ctx, session), session)
	ctx, known := withIDs(ctx)
	digest, err := a.traces.digest(ctx, a.evals.budget)
	if err != nil {
		return "", errors.Join(errNoDigest, err)
	}
	question := task + "\n" + digest + "\n"
	if earlier := a.sent.all(); len(earlier) > 0 {
		question += again
		for _, r := range earlier {
			question += "\nSent on " + r.Date + ":\n" + r.Text + "\n"
			known.add(r.Text) // it went through the filter too
		}
	}
	answer, err := a.reporter.Ask(ctx, []*schema.Message{schema.UserMessage(question)})
	if err != nil {
		return "", err
	}
	return filtered(clip(answer, maxReport), known, &run.Shown), nil
}

var paragraph = regexp.MustCompile(`\n[ \t\r]*\n\s*`)

// filtered returns the answer without unknown trace ids and links, and without the
// paragraphs that repeat private text. It looks before and after: taking something
// out can join two halves of a copy.
func filtered(answer string, known *knownIDs, seen *shown.Text) string {
	private := func(text string) bool {
		return secrets.Found(text) || secret.MatchString(text) || seen.CopiedIn(text)
	}
	var out []string
	for _, part := range paragraph.Split(strings.TrimSpace(answer), -1) {
		clean := report.WithoutLinks(known.onlyKnown(part))
		if private(part) || private(clean) {
			slog.Warn("part of a report withheld")
			clean = withheld
		}
		out = append(out, clean)
	}
	text := strings.Join(out, "\n\n")
	if private(text) || private(answer) && !strings.Contains(text, withheld) {
		return withheld
	}
	return text
}

// knownIDs are the trace ids of the rows that the model was shown. A long hexadecimal number
// anywhere else can be a key or a hash.
type knownIDs struct {
	mu    sync.Mutex
	known map[string]bool
}

type idsKey struct{}

func withIDs(ctx context.Context) (context.Context, *knownIDs) {
	i := &knownIDs{known: map[string]bool{}}
	return context.WithValue(ctx, idsKey{}, i), i
}

func idsIn(ctx context.Context) *knownIDs {
	i, _ := ctx.Value(idsKey{}).(*knownIDs)
	return i
}

// longHex is shorter than a trace id, to catch one that the model copied wrong.
var longHex = regexp.MustCompile(`[0-9a-fA-F]{20,}`)

func (i *knownIDs) add(text string) {
	if i == nil {
		return
	}
	i.mu.Lock()
	defer i.mu.Unlock()
	for _, id := range longHex.FindAllString(text, -1) {
		i.known[strings.ToLower(id)] = true
	}
}

func (i *knownIDs) onlyKnown(text string) string {
	i.mu.Lock()
	defer i.mu.Unlock()
	return longHex.ReplaceAllStringFunc(text, func(id string) string {
		if id = strings.ToLower(id); i.known[id] {
			return id
		}
		return "(unknown trace id removed)"
	})
}

type sentReport struct {
	Date string `json:"date"`
	Text string `json:"text"`
}

// sentReports are the last reports that reached the operator, in a file. Hermes does not
// remember them, and a reply on Telegram goes to Hermes.
type sentReports struct {
	mu   sync.Mutex
	path string
}

func newSentReports(dir string) *sentReports {
	return &sentReports{path: filepath.Join(dir, "reports.json")}
}

// all returns the reports, oldest first.
func (s *sentReports) all() []sentReport {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.read()
}

func (s *sentReports) read() []sentReport {
	body, err := os.ReadFile(s.path)
	var out []sentReport
	if err == nil {
		err = json.Unmarshal(body, &out)
	}
	if err != nil && !errors.Is(err, fs.ErrNotExist) {
		slog.Error("earlier reports not read", "error", err)
	}
	return out
}

func (s *sentReports) add(one sentReport) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	kept := append(s.read(), one)
	return writeJSON(s.path, kept[max(0, len(kept)-keptReports):])
}

// latest is what a conversation starts with, so that the operator can answer the report.
func (s *sentReports) latest() string {
	kept := s.all()
	if len(kept) == 0 {
		return ""
	}
	last := kept[len(kept)-1]
	return "This is the latest report you sent me, on " + last.Date + ":\n\n" + last.Text
}
