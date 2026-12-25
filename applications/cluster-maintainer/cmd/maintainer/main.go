// maintainer serves the agent that maintains the public repository over A2A.
// `maintainer check` does one scheduled check for updates and exits.
package main

import (
	"context"
	"log/slog"
	"os"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/maintainer"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(os.Args[1:]); err != nil {
		slog.Error("stopped", "agent", maintainer.Name, "error", err)
		os.Exit(1)
	}
}

func run(args []string) error {
	ctx := context.Background()
	if len(args) > 0 && args[0] == "check" {
		env, err := settings.Load(os.Getenv, maintainer.CheckSettings)
		if err != nil {
			return err
		}
		if err := limit(env); err != nil {
			return err
		}
		ctx, cancel := context.WithTimeout(ctx, maintainer.CheckTimeout)
		defer cancel()
		summary, err := maintainer.Check(ctx, env)
		slog.Info("scheduled check", "summary", summary)
		return err
	}
	env, err := settings.Load(os.Getenv, maintainer.Settings)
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
	handler, err := maintainer.NewHandler(ctx, env)
	if err != nil {
		return err
	}
	return server.Serve(maintainer.Name, listener, handler)
}

// limit leaves the program its own files and the proxy.
func limit(env map[string]string) error {
	api.UseProxy(env["PROXY_SOCKET"])
	return sandbox.Apply(env)
}
