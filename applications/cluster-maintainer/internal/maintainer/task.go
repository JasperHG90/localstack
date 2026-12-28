package maintainer

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
)

// CheckTimeout bounds one check for updates.
const CheckTimeout = 45 * time.Minute

// orchestrator reads what the diagnostician found in private logs. So nothing it
// writes may reach this agent's model, which publishes.
const orchestrator = "orchestrator"

// task reads a message from the orchestrator: `check`, or `update` and the name of
// a component. There is no version, because an address such as 10.0.0.5 looks like one.
func (m *Maintainer) task(caller string, message *a2a.Message) (*server.Task, error) {
	if caller != orchestrator {
		return nil, nil
	}
	work := &server.Task{Prompt: scheduledTask, Timeout: CheckTimeout, Begin: m.Begin, Answer: m.answer}
	var text string
	if len(message.Parts) == 1 {
		text = message.Parts[0].Text()
	}
	if text == "check" {
		return work, nil
	}
	name, isUpdate := strings.CutPrefix(text, "update ")
	c, err := m.component(name)
	if !isUpdate || err != nil {
		return nil, m.refusal()
	}
	work.Prompt = "Handle the update of " + c.Name + " to its newest release, and of nothing else."
	work.Begin = func(ctx context.Context) (context.Context, error) {
		ctx, err := m.Begin(ctx)
		if err == nil {
			current(ctx).only = c.Name
		}
		return ctx, err
	}
	return work, nil
}

func (m *Maintainer) refusal() error {
	var names []string
	for _, c := range m.Components {
		names = append(names, c.Name)
	}
	return errors.New("refused. Send `check`, or `update` and one of: " + strings.Join(names, ", "))
}

// answer holds no word of the model, which a release note can steer.
func (m *Maintainer) answer(ctx context.Context) string {
	run := current(ctx)
	run.mu.Lock()
	defer run.mu.Unlock()
	dry := m.Repo.DryRun != nil
	var out strings.Builder
	switch {
	case len(run.filed) == 0:
		out.WriteString("Nothing was filed.")
	case dry:
		fmt.Fprintf(&out, "Dry run. Items it would have filed: %d.", len(run.filed))
	default:
		fmt.Fprintf(&out, "Items filed: %d.", len(run.filed))
	}
	for _, f := range run.filed {
		out.WriteString("\n- " + f.what)
		if !dry {
			out.WriteString(": " + f.address)
		}
	}
	list := func(header string, items []filing) {
		if len(items) > 0 {
			out.WriteString("\n" + header)
		}
		for _, f := range items {
			out.WriteString("\n- " + f.what)
		}
	}
	list("GitHub did not take:", run.failed)
	list(fmt.Sprintf("Found, but over the limit of %d per run:", maxWrites), run.left)
	return out.String()
}
