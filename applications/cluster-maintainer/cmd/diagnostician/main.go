// diagnostician serves the agent that reads the cluster's private logs over A2A.
package main

import (
	"context"
	"log/slog"
	"os"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/diagnostician"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox"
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
	handler, err := diagnostician.NewHandler(context.Background(), env, facts)
	if err != nil {
		return err
	}
	return server.Serve(diagnostician.Name, listener, handler)
}

// limit leaves the program its own files and the proxy.
func limit(env map[string]string) error {
	api.UseProxy(env["PROXY_SOCKET"])
	return sandbox.Apply(env, env["MEMORY_DIR"])
}
