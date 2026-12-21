// llm-guard scores the newest user message of each model call against a folder
// of policies and tells agentgateway whether to let the call through.
package main

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"strings"
	"time"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("llm-guard stopped", "error", err)
		os.Exit(1)
	}
}

func run() error {
	env := map[string]string{}
	for _, name := range []string{"LISTEN_ADDR", "POLICY_DIR", "MODEL_URL", "MODEL", "TIMEOUT", "TRACES_URL"} {
		if env[name] = os.Getenv(name); env[name] == "" {
			return fmt.Errorf("%s is not set", name)
		}
	}
	timeout, err := time.ParseDuration(env["TIMEOUT"])
	if err != nil {
		return fmt.Errorf("TIMEOUT: %w", err)
	}
	policies, err := LoadPolicies(env["POLICY_DIR"])
	if err != nil {
		return err
	}
	skip := map[string]bool{}
	for _, caller := range strings.Fields(os.Getenv("SKIP_CALLERS")) {
		skip[caller] = true
	}
	guard := &Guard{
		Policies:    policies,
		Judge:       Judge{URL: env["MODEL_URL"], Model: env["MODEL"], Client: &http.Client{}},
		Timeout:     timeout,
		SkipCallers: skip,
		Tracer:      NewTracer(env["TRACES_URL"]),
	}
	slog.Info("llm-guard started", "policies", len(policies), "model", env["MODEL"])
	server := &http.Server{Addr: env["LISTEN_ADDR"], Handler: guard.Handler(), ReadHeaderTimeout: 5 * time.Second}
	if err := server.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
