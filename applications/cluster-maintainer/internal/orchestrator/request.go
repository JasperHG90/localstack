package orchestrator

import (
	"cmp"
	"context"
	"errors"
	"fmt"
	"log/slog"
	"slices"
	"strings"

	"github.com/a2aproject/a2a-go/v2/a2a"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
)

const (
	operatorCaller = "operator"
	hermesCaller   = "hermes"
)

// task decides what a message does. Only the operator's reaches the model. Any other
// caller may read private logs, or text that a stranger wrote, and what the maintainer
// does is public: so it gets text that code wrote, and Hermes can pick from fixed work.
func (o *Orchestrator) task(caller string, message *a2a.Message) (*server.Task, error) {
	var text string
	if len(message.Parts) == 1 {
		text = strings.TrimSpace(message.Parts[0].Text())
	}
	name, isUpdate := strings.CutPrefix(text, "update ")
	known := text == "check" || isUpdate && slices.Contains(o.components, name)
	answer := o.lastReport
	switch {
	case known && (caller == operatorCaller || caller == hermesCaller):
		answer = func(ctx context.Context) string { return o.order(ctx, text) }
	case caller == operatorCaller:
		return nil, nil
	case isUpdate && caller == hermesCaller:
		answer = func(context.Context) string { return o.unknown() }
	}
	return &server.Task{Answer: answer, Timeout: server.RunTimeout}, nil
}

func (o *Orchestrator) unknown() string {
	return "Nothing was started, because the maintainer does not watch that. It watches: " + strings.Join(o.components, ", ") + "."
}

// order starts work, and says what came of it without the text of an error.
func (o *Orchestrator) order(ctx context.Context, work string) string {
	_, err := o.start(ctx, work)
	switch {
	case errors.Is(err, errBusy):
		return "Nothing was started, because the maintainer does one thing at a time. " + o.state()
	case err != nil:
		slog.Error("work not started", "work", work, "error", err)
		return "Nothing was started. The maintainer is off, out of reach or did not take it. The cause is in the log of " + Name + "."
	}
	return "Started. It can take 45 minutes, and the operator gets the report on Telegram. " + o.state()
}

// state says what the maintainer is doing. The orchestrator's model once said that work
// had started when none had, so this stands under each of its answers.
func (o *Orchestrator) state() string {
	o.mu.Lock()
	defer o.mu.Unlock()
	return o.stateLocked()
}

func (o *Orchestrator) stateLocked() string {
	if o.last == nil {
		return "The orchestrator has given the maintainer no work since it started, " + o.started.UTC().Format(reportTime) + "."
	}
	started := o.last.name() + ", started " + o.last.started.UTC().Format(reportTime) + "."
	if o.last.ended {
		return "The maintainer is not working. Its last work was the " + started
	}
	return "The maintainer is working on the " + started
}

// lastReport is what every caller may know.
func (o *Orchestrator) lastReport(context.Context) string {
	o.mu.Lock()
	defer o.mu.Unlock()
	out := fmt.Sprintf("%s\n\nLast report:\n%s", o.stateLocked(), cmp.Or(o.report, "None yet."))
	if o.missed != "" {
		out += "\n\n" + o.missed
	}
	return out
}
