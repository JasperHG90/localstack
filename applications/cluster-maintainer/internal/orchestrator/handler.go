package orchestrator

import (
	"context"
	"net/http"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"
	"github.com/cloudwego/eino/schema"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/components"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

// Name is the agent's name on its card and in its log.
const Name = "cluster-orchestrator"

// Settings are the program's environment variables.
var Settings = settings.Names{
	Required: []string{
		"LISTEN_ADDR", "PUBLIC_URL", "CALLERS_FILE", "MODEL_URL", "MODEL", "GATEWAY_TOKEN_FILE", "PROXY_SOCKET",
		"DIAGNOSTICIAN_URL", "DIAGNOSTICIAN_TOKEN_FILE", "MAINTAINER_URL", "MAINTAINER_TOKEN_FILE", "CHECK_AT",
		"REPORT_URL", "REPORT_SECRET_FILE",
	},
	Forbidden: []string{
		"GITHUB_TOKEN_FILE", "GITHUB_REPO",
		"OPENOBSERVE_URL", "OPENOBSERVE_LOGIN_FILE", "NOMAD_URL", "NOMAD_TOKEN_FILE", "MEMORY_DIR",
	},
}

// New returns the orchestrator with the settings in env.
func New(ctx context.Context, env map[string]string) (*Orchestrator, error) {
	diagnostician, err := client(ctx, env["DIAGNOSTICIAN_URL"], env["DIAGNOSTICIAN_TOKEN_FILE"], server.RunTimeout)
	if err != nil {
		return nil, err
	}
	maintainer, err := client(ctx, env["MAINTAINER_URL"], env["MAINTAINER_TOKEN_FILE"], 30*time.Second)
	if err != nil {
		return nil, err
	}
	watched, err := components.Load()
	if err != nil {
		return nil, err
	}
	o := &Orchestrator{
		Diagnostician: diagnostician, Maintainer: maintainer, AnswerTime: answerTime,
		Reports: newReporter(env["REPORT_URL"], env["REPORT_SECRET_FILE"]), started: time.Now(),
	}
	for _, c := range watched {
		o.components = append(o.components, c.Name)
	}
	return o, nil
}

func client(ctx context.Context, url, tokenFile string, timeout time.Duration) (*a2aclient.Client, error) {
	return a2aclient.NewFromEndpoints(ctx,
		[]*a2a.AgentInterface{a2a.NewAgentInterface(url, a2a.TransportProtocolJSONRPC)},
		a2aclient.WithJSONRPCTransport(api.TokenClient("Authorization", "Bearer ", tokenFile, timeout)))
}

// NewHandler serves o as an agent. Its conversations end when the program stops.
func NewHandler(ctx context.Context, env map[string]string, o *Orchestrator) (http.Handler, error) {
	callers, err := server.LoadCallers(env["CALLERS_FILE"])
	if err != nil {
		return nil, err
	}
	tools, err := o.Tools()
	if err != nil {
		return nil, err
	}
	model := agent.ModelConfig{
		URL: env["MODEL_URL"], Name: env["MODEL"],
		Client: api.GatewayClient(env["GATEWAY_TOKEN_FILE"], 5*time.Minute),
	}
	orchestrate, err := agent.New(ctx, model, Name, instruction, tools, 10)
	if err != nil {
		return nil, err
	}
	return server.New(server.Config{
		Agent:         orchestrate,
		Begin:         func(ctx context.Context, _ string, _ []*schema.Message) (context.Context, error) { return ctx, nil },
		Card:          card(env["PUBLIC_URL"]),
		Callers:       callers,
		Task:          o.task,
		Footer:        o.state,
		Conversations: &server.InProcess{},
		Metrics:       o.Reports.metrics,
	}), nil
}

func card(publicURL string) *a2a.AgentCard {
	return server.NewCard(Name, "The contact for a homelab cluster and its public repository. The operator gets answers and can start work. Any other agent gets the maintainer's last report and whether it is working, whatever it asks.", publicURL, a2a.AgentSkill{
		ID: "orchestrate", Name: "Look after the cluster", Tags: []string{"health", "updates"},
		Description: "Tells how the last check for updates went. For the operator it also gets a diagnosis of the cluster. The operator and Hermes start a check with `check`, and the update of one component with `update` and its name.",
		Examples:    []string{"Why does openviking keep restarting?", "What is up?", "check", "update alloy"},
	})
}
