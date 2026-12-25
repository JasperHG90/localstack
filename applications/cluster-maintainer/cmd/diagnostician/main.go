// diagnostician serves the agent that reads the cluster's private logs over A2A.
package main

import (
	"context"
	"log/slog"
	"os"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/diagnostician"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("stopped", "agent", diagnostician.Name, "error", err)
		os.Exit(1)
	}
}

func run() error {
	env, err := settings.Load(os.Getenv, diagnostician.Settings)
	if err != nil {
		return err
	}
	memory, err := diagnostician.OpenMemory(env["MEMORY_DIR"])
	if err != nil {
		return err
	}
	handler, err := diagnostician.NewHandler(context.Background(), env, memory)
	if err != nil {
		return err
	}
	return server.Serve(diagnostician.Name, env["LISTEN_ADDR"], handler)
}
