// analyst serves the agent that reads the traces of the lab's AI agents, and reports on
// them once a day when REPORT_AT is set.
package main

import (
	"context"
	"fmt"
	"log/slog"
	"os"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/analyst"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/schedule"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("stopped", "agent", analyst.Name, "error", err)
		os.Exit(1)
	}
}

func run() error {
	ctx := context.Background()
	env, err := settings.Load(os.Getenv, analyst.Settings)
	if err != nil {
		return err
	}
	var at schedule.Time
	if env["REPORT_AT"] != "" {
		if at, err = schedule.ParseDaily(env["REPORT_AT"]); err != nil {
			return fmt.Errorf("REPORT_AT=%w", err)
		}
	}
	listener, err := server.Listen(env["LISTEN_ADDR"])
	if err != nil {
		return err
	}
	if err := limit(env); err != nil {
		return err
	}
	facts, err := memory.Open(env["MEMORY_DIR"])
	if err != nil {
		return err
	}
	a, err := analyst.New(ctx, env, facts)
	if err != nil {
		return err
	}
	handler, err := a.Handler(env)
	if err != nil {
		return err
	}
	if env["REPORT_AT"] != "" {
		go at.Run(ctx, a.Report)
	}
	return server.Serve(analyst.Name, listener, handler)
}

// limit leaves the program its own files and the proxy.
func limit(env map[string]string) error {
	api.UseProxy(env["PROXY_SOCKET"])
	return sandbox.Apply(env, env["MEMORY_DIR"])
}
