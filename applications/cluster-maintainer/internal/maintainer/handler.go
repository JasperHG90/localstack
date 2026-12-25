// Package maintainer keeps the public repository up to date with issues and draft
// pull requests. It holds no credential for the cluster and cannot call an agent
// that does.
package maintainer

import (
	"context"
	"net/http"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

// Name is the agent's name on its card and in its log.
const Name = "localstack-maintainer"

// CheckSettings are the environment variables of one scheduled check.
var CheckSettings = settings.Names{
	Required:  []string{"MODEL_URL", "MODEL", "GATEWAY_TOKEN_FILE", "PROXY_SOCKET", "GITHUB_REPO", "GITHUB_TOKEN_FILE"},
	Optional:  []string{"DRY_RUN"},
	Forbidden: []string{"OPENOBSERVE_URL", "OPENOBSERVE_LOGIN_FILE", "NOMAD_URL", "NOMAD_TOKEN_FILE", "MEMORY_DIR"},
}

// Settings are the environment variables of the server.
var Settings = settings.Names{
	Required:  append([]string{"LISTEN_ADDR", "PUBLIC_URL", "CALLERS_FILE"}, CheckSettings.Required...),
	Optional:  CheckSettings.Optional,
	Forbidden: CheckSettings.Forbidden,
}

// refused callers can reach the diagnostician, so they could carry private log
// lines into a public issue.
var refused = []string{"hermes"}

// New returns the maintainer with the settings in env, and its agent.
func New(ctx context.Context, env map[string]string) (*Maintainer, *agent.Agent, error) {
	components, err := LoadComponents()
	if err != nil {
		return nil, nil, err
	}
	m := &Maintainer{
		Repo: &Repo{
			Name:     env["GITHUB_REPO"],
			API:      api.New("https://api.github.com", api.TokenClient("Authorization", "Bearer ", env["GITHUB_TOKEN_FILE"], time.Minute)),
			Archives: "https://codeload.github.com",
			DryRun:   env["DRY_RUN"] != "",
		},
		Components: components,
	}
	tools, err := m.Tools()
	if err != nil {
		return nil, nil, err
	}
	model := agent.ModelConfig{
		URL: env["MODEL_URL"], Name: env["MODEL"],
		Client: api.TokenClient("Authorization", "Bearer ", env["GATEWAY_TOKEN_FILE"], 5*time.Minute),
	}
	maintain, err := agent.New(ctx, model, Name, instruction, tools, 60)
	return m, maintain, err
}

// Check does the scheduled check once and returns the agent's summary.
func Check(ctx context.Context, env map[string]string) (string, error) {
	m, maintain, err := New(ctx, env)
	if err != nil {
		return "", err
	}
	if ctx, err = m.Begin(ctx); err != nil {
		return "", err
	}
	return maintain.Ask(ctx, []*schema.Message{schema.UserMessage(scheduledTask)})
}

// NewHandler serves the agent with the settings in env. Its conversations end when
// the program stops.
func NewHandler(ctx context.Context, env map[string]string) (http.Handler, error) {
	callers, err := server.LoadCallers(env["CALLERS_FILE"])
	if err != nil {
		return nil, err
	}
	m, maintain, err := New(ctx, env)
	if err != nil {
		return nil, err
	}
	return server.New(server.Config{
		Agent:         maintain,
		Begin:         func(ctx context.Context, _ string) (context.Context, error) { return m.Begin(ctx) },
		Card:          card(env["PUBLIC_URL"]),
		Callers:       callers,
		Refused:       refused,
		Conversations: &server.InProcess{},
	}), nil
}

func card(publicURL string) *a2a.AgentCard {
	return server.NewCard(Name, "Maintains the public localstack repository: updates, release notes, issues and small pull requests. Cannot see the cluster.", publicURL, a2a.AgentSkill{
		ID: "maintain", Name: "Maintain the localstack repository", Tags: []string{"updates", "release-notes", "github"},
		Description: "Checks for updates and reads their release notes, files issues, and opens draft pull requests for updates and simple changes. What it files is public.",
		Examples:    []string{"What does the newest Alloy change for us?", "Open a pull request that pins the rclone backup image."},
	})
}
