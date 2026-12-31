// orchestrator serves the agent that the operator asks over A2A. It asks the other
// two, and starts the check for updates on a schedule.
package main

import (
	"context"
	"fmt"
	"log/slog"
	"os"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/orchestrator"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/schedule"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("stopped", "agent", orchestrator.Name, "error", err)
		os.Exit(1)
	}
}

func run() error {
	ctx := context.Background()
	env, err := settings.Load(os.Getenv, orchestrator.Settings)
	if err != nil {
		return err
	}
	at, err := schedule.ParseWeekly(env["CHECK_AT"])
	if err != nil {
		return fmt.Errorf("CHECK_AT=%w", err)
	}
	listener, err := server.Listen(env["LISTEN_ADDR"])
	if err != nil {
		return err
	}
	if err := limit(env); err != nil {
		return err
	}
	o, err := orchestrator.New(ctx, env)
	if err != nil {
		return err
	}
	handler, err := orchestrator.NewHandler(ctx, env, o)
	if err != nil {
		return err
	}
	go at.Run(ctx, o.Check)
	return server.Serve(orchestrator.Name, listener, handler)
}

// limit leaves the program its own files and the proxy.
func limit(env map[string]string) error {
	api.UseProxy(env["PROXY_SOCKET"])
	return sandbox.Apply(env)
}
