// cluster-agent serves two agents over A2A. One diagnoses the cluster from
// OpenObserve. The other maintains the public localstack repository and cannot see the
// cluster. `cluster-agent maintain` runs the second one's scheduled check.
package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"time"

	"github.com/cloudwego/eino/schema"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("cluster-agent stopped", "error", err)
		os.Exit(1)
	}
}

func run() error {
	env := map[string]string{}
	for _, name := range []string{
		"LISTEN_ADDR", "PUBLIC_URL", "MAINTAINER_PUBLIC_URL", "CALLERS_FILE",
		"MODEL_URL", "MODEL", "EMBEDDING_MODEL", "GATEWAY_TOKEN_FILE", "MEMORY_DIR",
		"OPENOBSERVE_URL", "OPENOBSERVE_LOGIN_FILE",
		"GITHUB_REPO", "GITHUB_TOKEN_FILE", "HERMES_URL",
	} {
		if env[name] = os.Getenv(name); env[name] == "" {
			return fmt.Errorf("%s is not set", name)
		}
	}
	ctx := context.Background()
	gateway := func(timeout time.Duration) *http.Client {
		return tokenClient("Authorization", "Bearer ", env["GATEWAY_TOKEN_FILE"], timeout)
	}
	model := ModelConfig{URL: env["MODEL_URL"], Name: env["MODEL"], Client: gateway(5 * time.Minute)}

	components, err := LoadComponents()
	if err != nil {
		return err
	}
	maintainer := &Maintainer{
		Repo: &Repo{
			Name:     env["GITHUB_REPO"],
			API:      API{"https://api.github.com", tokenClient("Authorization", "Bearer ", env["GITHUB_TOKEN_FILE"], time.Minute)},
			Archives: "https://codeload.github.com",
			DryRun:   os.Getenv("DRY_RUN") != "",
		},
		Components: components,
		Hermes:     &Hermes{API{env["HERMES_URL"], gateway(5 * time.Minute)}},
	}
	tools, err := maintainer.Tools()
	if err != nil {
		return err
	}
	maintain, err := NewAgent(ctx, model, "localstack-maintainer", maintainerInstruction, tools, 60)
	if err != nil {
		return err
	}
	if len(os.Args) > 1 && os.Args[1] == "maintain" {
		ctx, cancel := context.WithTimeout(ctx, 45*time.Minute)
		defer cancel()
		if ctx, err = maintainer.Begin(ctx, "schedule"); err != nil {
			return err
		}
		summary, err := maintain.Ask(ctx, []*schema.Message{schema.UserMessage(scheduledTask)})
		slog.Info("scheduled check", "summary", summary)
		return err
	}

	cluster := &Cluster{OpenObserve: API{env["OPENOBSERVE_URL"], tokenClient("Authorization", "Basic ", env["OPENOBSERVE_LOGIN_FILE"], 30*time.Second)}}
	if nomad := os.Getenv("NOMAD_URL"); nomad != "" {
		cluster.Nomad = &API{nomad, tokenClient("X-Nomad-Token", "", os.Getenv("NOMAD_TOKEN_FILE"), 20*time.Second)}
	}
	if tools, err = cluster.Tools(); err != nil {
		return err
	}
	memory, err := OpenMemory(env["MEMORY_DIR"])
	if err != nil {
		return err
	}
	memory.Embed = Embedder(API{env["MODEL_URL"], gateway(time.Minute)}, env["EMBEDDING_MODEL"])
	memory.Known = cluster.Known
	remembering, err := memory.Tools()
	if err != nil {
		return err
	}
	tools = append(tools, remembering...)
	diagnose, err := NewAgent(ctx, model, "cluster-agent", diagnoseInstruction, tools, 20)
	if err != nil {
		return err
	}
	callers, err := LoadCallers(env["CALLERS_FILE"])
	if err != nil {
		return err
	}
	mux := http.NewServeMux()
	mux.Handle("/", NewServer(diagnose, nil, callers, diagnoseCard(env["PUBLIC_URL"]), memory))
	mux.Handle("/maintainer/", http.StripPrefix("/maintainer", NewServer(maintain, maintainer.Begin, callers, maintainerCard(env["MAINTAINER_PUBLIC_URL"]), memory)))
	slog.Info("cluster-agent started", "model", env["MODEL"], "callers", len(callers), "nomad_fallback", cluster.Nomad != nil, "dry_run", maintainer.Repo.DryRun)
	server := &http.Server{
		Addr:              env["LISTEN_ADDR"],
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
	}
	if err := server.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
