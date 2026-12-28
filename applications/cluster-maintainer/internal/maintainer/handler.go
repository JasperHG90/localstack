// Package maintainer keeps the public repository up to date with issues and draft
// pull requests. It holds no credential for the cluster and cannot call an agent
// that does.
package maintainer

import (
	"cmp"
	"context"
	"errors"
	"net/http"
	"os"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/components"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

// Name is the agent's name on its card, in its log and in its sessions.
const Name = "cluster-maintainer"

// CheckSettings are the environment variables of one scheduled check.
var CheckSettings = settings.Names{
	Required:  []string{"MODEL_URL", "MODEL", "GATEWAY_TOKEN_FILE", "PROXY_SOCKET", "GITHUB_REPO", "GITHUB_TOKEN_FILE"},
	Optional:  []string{"DRY_RUN", "GITHUB_API_URL", "GITHUB_ARCHIVE_URL"},
	Forbidden: []string{"OPENOBSERVE_URL", "OPENOBSERVE_LOGIN_FILE", "NOMAD_URL", "NOMAD_TOKEN_FILE", "MEMORY_DIR", "DIAGNOSTICIAN_TOKEN_FILE", "MAINTAINER_TOKEN_FILE"},
}

// Settings are the environment variables of the server.
var Settings = settings.Names{
	Required:  append([]string{"LISTEN_ADDR", "PUBLIC_URL", "CALLERS_FILE"}, CheckSettings.Required...),
	Optional:  CheckSettings.Optional,
	Forbidden: CheckSettings.Forbidden,
}

const (
	githubAPI      = "https://api.github.com"
	githubArchives = "https://codeload.github.com"
)

// repo returns the repository in env. The token goes to the API's address and the
// archive decides what the agent reads, so another address is for a dry run only.
func repo(env map[string]string) (*Repo, error) {
	address, archives := cmp.Or(env["GITHUB_API_URL"], githubAPI), cmp.Or(env["GITHUB_ARCHIVE_URL"], githubArchives)
	r := &Repo{
		Name:     env["GITHUB_REPO"],
		API:      api.New(address, api.TokenClient("Authorization", "Bearer ", env["GITHUB_TOKEN_FILE"], time.Minute)),
		Archives: archives,
	}
	if env["DRY_RUN"] != "" {
		r.DryRun = os.Stdout
	} else if address != githubAPI || archives != githubArchives {
		return nil, errors.New("GITHUB_API_URL and GITHUB_ARCHIVE_URL may differ from GitHub's own only when DRY_RUN is set")
	}
	return r, nil
}

// refused callers can reach the diagnostician, so they could carry private log
// lines into a public issue.
var refused = []string{"hermes"}

// New returns the maintainer with the settings in env, and its agent.
func New(ctx context.Context, env map[string]string) (*Maintainer, *agent.Agent, error) {
	components, err := components.Load()
	if err != nil {
		return nil, nil, err
	}
	github, err := repo(env)
	if err != nil {
		return nil, nil, err
	}
	m := &Maintainer{Repo: github, Components: components}
	tools, err := m.Tools()
	if err != nil {
		return nil, nil, err
	}
	model := agent.ModelConfig{
		URL: env["MODEL_URL"], Name: env["MODEL"],
		Client: api.GatewayClient(env["GATEWAY_TOKEN_FILE"], 5*time.Minute),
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
	ctx = api.WithSession(ctx, Name+"/check/"+time.Now().UTC().Format(time.RFC3339))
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
	return newServer(m, maintain, callers, env["PUBLIC_URL"]), nil
}

func newServer(m *Maintainer, maintain *agent.Agent, callers server.Callers, publicURL string) http.Handler {
	return server.New(server.Config{
		Agent:         maintain,
		Begin:         func(ctx context.Context, _ string, _ []*schema.Message) (context.Context, error) { return m.Begin(ctx) },
		Card:          card(publicURL),
		Callers:       callers,
		Refused:       refused,
		Conversations: &server.InProcess{},
		Task:          m.task,
	})
}

func card(publicURL string) *a2a.AgentCard {
	return server.NewCard(Name, "Maintains the public localstack repository: updates, release notes, issues and small pull requests. Cannot see the cluster.", publicURL, a2a.AgentSkill{
		ID: "maintain", Name: "Maintain the localstack repository", Tags: []string{"updates", "release-notes", "github"},
		Description: "Checks for updates and reads their release notes, files issues, and opens draft pull requests for updates and small documentation changes. What it files is public.",
		Examples:    []string{"What does the newest Alloy change for us?", "Open a pull request that fixes the port in docs/reference/openviking.md."},
	})
}
