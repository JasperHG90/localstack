package diagnostician

import (
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"log/slog"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/components"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/report"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
)

// alerter is the one caller that hands in alerts. It cannot ask a question, and
// never gets a diagnosis back.
const alerter = "openobserve"

const (
	gatherFor  = 2 * time.Minute // from the first alert of a group
	quietAfter = 4 * time.Hour   // before the same alert starts another diagnosis
)

// alert is the same one again when both match. The description names the node or job.
type alert struct{ name, description string }

// alerts are diagnosed one group at a time. A restart forgets them all.
type alerts struct {
	ctx     context.Context
	agent   *agent.Agent
	reports *report.Sender
	watched []components.Component

	mu      sync.Mutex
	taken   map[alert]time.Time
	waiting []alert
	since   time.Time // when the first of waiting came
	running bool
}

// alertText is the template in deployments/applications/openobserve/alerts/diagnostician.json.
var alertText = regexp.MustCompile(`(?s)^\[(\w+)\] ([^\n]+)\n(.*\S.*)$`)

func (a *alerts) task(caller string, message *a2a.Message) (*server.Task, error) {
	if caller != alerter {
		return nil, nil
	}
	var text strings.Builder
	for _, part := range message.Parts {
		text.WriteString(part.Text())
	}
	found := alertText.FindStringSubmatch(text.String())
	if found == nil {
		return nil, errors.New("this caller may only hand in alerts")
	}
	return &server.Task{Answer: func(context.Context) string {
		if found[1] != "firing" {
			return "Nothing to do for an alert that is not firing."
		}
		return a.take(alert{found[2], found[3]})
	}}, nil
}

func (a *alerts) take(one alert) string {
	a.mu.Lock()
	defer a.mu.Unlock()
	now := time.Now()
	for old, at := range a.taken {
		if now.Sub(at) >= quietAfter {
			delete(a.taken, old)
		}
	}
	if _, again := a.taken[one]; again {
		return "This alert was taken before, in the last four hours."
	}
	a.taken[one] = now
	if len(a.waiting) == 0 {
		a.since = now
	}
	a.waiting = append(a.waiting, one)
	if !a.running {
		a.running = true
		go a.run()
	}
	return "The alert is taken. The operator gets the diagnosis."
}

// run diagnoses until no alert waits.
func (a *alerts) run() {
	for {
		a.mu.Lock()
		if len(a.waiting) == 0 {
			a.running = false
			a.mu.Unlock()
			return
		}
		ready := a.since.Add(gatherFor)
		a.mu.Unlock()
		time.Sleep(time.Until(ready))
		a.mu.Lock()
		group := a.waiting
		a.waiting = nil
		a.mu.Unlock()

		text := a.diagnose(group)
		// It can take an hour when Hermes is down, and the next alert should not wait.
		go a.reports.Send(a.ctx, text)
	}
}

// diagnose returns the report on group.
func (a *alerts) diagnose(group []alert) string {
	var report strings.Builder
	report.WriteString("Diagnosis of what OpenObserve raised:\n")
	for _, one := range group {
		report.WriteString("- " + one.line() + "\n")
	}
	report.WriteString("\n")

	ctx, cancel := context.WithTimeout(a.ctx, server.RunTimeout)
	defer cancel()
	session := Name + "/" + alerter + "/" + rand.Text()
	question := []*schema.Message{schema.UserMessage(a.question(group))}
	ctx, err := begin(api.WithSession(ctx, session), session, question)
	var answer string
	start := time.Now()
	if err == nil {
		answer, err = a.agent.Ask(ctx, question)
	}
	slog.Info("alerts diagnosed", "alerts", len(group), "seconds", time.Since(start).Seconds(), "error", err)
	if err != nil {
		report.WriteString("The diagnosis failed before it reached an answer. The cause is in the log of " + Name + ".")
		return report.String()
	}
	answer, component := a.update(answer)
	diagnosis := filtered(ctx, answer, withoutLinks)
	report.WriteString(diagnosis)
	if component != "" && diagnosis != noHeadings {
		report.WriteString("\n\nA newer version may help. To start the update, tell Hermes: update " + component)
	}
	return report.String()
}

func (a *alerts) question(group []alert) string {
	var out strings.Builder
	out.WriteString("OpenObserve raised these alerts in the last minutes. Find out what is wrong. They may share one cause.\n\n")
	for _, one := range group {
		fmt.Fprintf(&out, "%s: %s\n\n", one.name, one.description)
	}
	out.WriteString("Only when a newer version of one of the components below may remove the cause, end your answer with one more line: Update: and the name of that component. Components:")
	for _, c := range a.watched {
		out.WriteString(" " + c.Name)
	}
	return out.String()
}

var updateLine = regexp.MustCompile(`(?i)\n[ \t#*_]*update[ \t*_]*:([^\n]*)\s*$`)

// update takes the line about an update off the end of answer when it names a
// component that the maintainer watches, and returns that name.
func (a *alerts) update(answer string) (string, string) {
	at := updateLine.FindStringSubmatchIndex(answer)
	if at == nil {
		return answer, ""
	}
	name := strings.ToLower(strings.Trim(answer[at[2]:at[3]], " \t\r*_`."))
	if !slices.ContainsFunc(a.watched, func(c components.Component) bool { return c.Name == name }) {
		return answer, ""
	}
	return answer[:at[0]], name
}

var tags = regexp.MustCompile(`^(\[\w+\] )+`)

// line names the alert for the operator. The first sentence of a description holds
// its label, such as the node.
func (one alert) line() string {
	first, _, _ := strings.Cut(tags.ReplaceAllString(one.description, ""), ". ")
	first = strings.TrimSuffix(first, ".") + "."
	name, line := withoutLinks(one.name), withoutLinks(one.name+": "+first)
	switch {
	case secrets.Found(name):
		return "An alert whose text is withheld, because it holds a secret."
	case secrets.Found(line):
		return name + ": withheld, because the text holds a secret."
	}
	return line
}

var (
	// The target of a Markdown link may hold one pair of parentheses.
	markdownLink = regexp.MustCompile(`!?\[([^\[\]]*)\]\((?:[^()]|\([^()]*\))*\)`)
	bareLink     = regexp.MustCompile(`(?i)<?[a-z][a-z0-9+.-]*://[^\s<>]*>?`)
)

// withoutLinks keeps the words of a link and drops its target, because Hermes makes
// every link one that can be clicked. It goes on until nothing changes: taking one
// link out can make another.
func withoutLinks(text string) string {
	for {
		next := markdownLink.ReplaceAllString(text, "$1")
		next = bareLink.ReplaceAllStringFunc(next, func(link string) string {
			return "(link removed)" + link[len(strings.TrimRight(link, ".,;:!?)")):]
		})
		if next == text {
			return strings.ReplaceAll(text, "](", "] (")
		}
		text = next
	}
}
