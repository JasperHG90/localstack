package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// crash is the one problem on the fake cluster.
const crash = "web was killed: out of memory, limit 64 MiB"

// traced has every column that the analyst asks for, for each of its queries.
var traced = map[string]any{
	"caller": "hermes", "agent": "hermes", "model": "fake", "tool": "viking_search", "status": "403", "session": "s-1",
	"calls": 12, "failed": 3, "tokens": 4096, "times": 5, "maybe_errors": 2, "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
	"arguments": `{"query":"oranges"}`, "result": "error: no index",
}

func openObserve(mux *http.ServeMux) {
	mux.HandleFunc("POST /api/default/_search", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Query().Get("type") == "traces" {
			answer(w, map[string]any{"hits": []any{traced}})
			return
		}
		answer(w, map[string]any{"hits": []any{map[string]any{
			"_timestamp": time.Now().UnixMicro(), "host": "node-1", "nomad_job": "web", "task": "web", "body": crash,
		}}})
	})
	metrics := func(w http.ResponseWriter, _ *http.Request) {
		answer(w, map[string]any{"data": map[string]any{"result": []any{
			map[string]any{"metric": map[string]string{"instance": "node-1"}, "value": []any{time.Now().Unix(), "1"}},
		}}})
	}
	mux.HandleFunc("GET /api/default/prometheus/api/v1/query", metrics)
	mux.HandleFunc("GET /api/default/prometheus/api/v1/query_range", metrics)
}

// pins holds a line for every pin in components.yaml.
var pins = map[string]string{
	"deployments/applications/services.tf":                             `agentgateway_version = "1.0.0"` + "\n" + `image = "volcengine/openviking:v1.0.0"`,
	"deployments/infrastructure/services/alloy.hcl":                    "# The log shipper.\n" + `image = "grafana/alloy:v1.0.0"`,
	"deployments/applications/services/embark.hcl":                     `image = "kitops-ml/kitops:v1.0.0"`,
	"deployments/infrastructure/services/node-exporter.hcl":            `image = "prom/node-exporter:v1.0.0"`,
	"deployments/infrastructure/services/oauth2-proxy.hcl":             `image = "oauth2-proxy/oauth2-proxy:v1.0.0"`,
	"deployments/infrastructure/services/oauth2-proxy-registry-ui.hcl": `image = "oauth2-proxy/oauth2-proxy:v1.0.0"`,
	"deployments/infrastructure/services/postgres.hcl":                 `image = "postgres-exporter:v1.0.0"`,
	"deployments/infrastructure/services/prometheus.hcl":               `image = "prom/prometheus:v1.0.0"`,
	"deployments/infrastructure/services/nats.hcl":                     `image = "prometheus-nats-exporter:1.0.0"` + "\n" + `image = "docker.io/nats:1.0-alpine"`,
	"deployments/infrastructure/services/restore-s3.hcl":               `image = "rclone/rclone:1.0.0"`,
	"deployments/applications/services/registry.hcl":                   `image = "library/registry:1.0.0"`,
	"deployments/infrastructure/services/seaweedfs.hcl":                `image = "chrislusf/seaweedfs:1.0.0"`,
	"bootstrap/inventory/group_vars/all.yml":                           "  consul: 1.0.0-1\n  vault: 1.0.0-1\n  nomad: 1.0.0-1\n  nomad-driver-podman: 1.0.0-1",
	"bootstrap/roles/macos_hermes/defaults/main.yml":                   "macos_hermes_version: 1.0.0",
	"deployments/applications/services/dex.hcl":                        "digest ALONE (tag v1.0.0)",
	"deployments/infrastructure/services/acme.hcl":                     "digest ALONE (tag v1.0.0)",
	"deployments/applications/services/openfga.hcl":                    "digest ALONE (tag v1.0.0)",
	"deployments/applications/services/openobserve.hcl":                "digest ALONE (tag v1.0.0)",
	"deployments/infrastructure/services/otel-hostmetrics.hcl":         "collector-contrib 1.0.0, pinned",
	"deployments/applications/services/otel-postgres.hcl":              "collector-contrib 1.0.0, the image",
}

// releases holds the two upstream projects that have a newer version.
var releases = map[string]string{
	"grafana/alloy":   "Fixes a leak when a log file is rotated.",
	"hashicorp/nomad": "Removes a field that some clients read.",
}

func github(mux *http.ServeMux) {
	mux.HandleFunc("GET /repos/{owner}/{name}/commits/main", func(w http.ResponseWriter, _ *http.Request) {
		answer(w, map[string]string{"sha": "0000000"})
	})
	mux.HandleFunc("GET /archives/{owner}/{name}/tar.gz/{commit}", func(w http.ResponseWriter, _ *http.Request) {
		if err := archive(w); err != nil {
			log.Print(err)
		}
	})
	mux.HandleFunc("GET /repos/{owner}/{name}/releases", func(w http.ResponseWriter, r *http.Request) {
		notes, found := releases[r.PathValue("owner")+"/"+r.PathValue("name")]
		if !found {
			answer(w, []any{})
			return
		}
		answer(w, []any{map[string]string{"tag_name": "v1.1.0", "published_at": "2026-01-01T00:00:00Z", "body": notes}})
	})
	for _, empty := range []string{"issues", "pulls", "git/matching-refs/"} {
		mux.HandleFunc("GET /repos/{owner}/{name}/"+empty, func(w http.ResponseWriter, _ *http.Request) { answer(w, []any{}) })
	}
	mux.HandleFunc("POST /repos/", func(w http.ResponseWriter, r *http.Request) {
		log.Print("GitHub got a write: " + r.URL.Path)
		http.Error(w, "the agents run dry here", http.StatusForbidden)
	})
}

func archive(w io.Writer) error {
	zipped := gzip.NewWriter(w)
	files := tar.NewWriter(zipped)
	for path, text := range pins {
		if err := files.WriteHeader(&tar.Header{Name: "repo/" + path, Mode: 0o644, Size: int64(len(text)), Typeflag: tar.TypeReg}); err != nil {
			return err
		}
		if _, err := io.WriteString(files, text); err != nil {
			return err
		}
	}
	if err := files.Close(); err != nil {
		return err
	}
	return zipped.Close()
}

type call struct{ tool, args string }

var (
	diagnosis = []call{
		{"recall", `{"query":"what is wrong?"}`},
		{"query_metrics", `{"query":"up"}`},
		{"search_logs", `{"stream":"nomad"}`},
	}
	traceQuestion = []call{
		{"recall", `{"query":"what is normal?"}`},
		{"model_calls", `{"failed":true}`},
	}
	updateCheck = []call{
		{"list_updates", `{}`},
		{"release_notes", `{"component":"alloy"}`},
		{"list_work", `{}`},
		{"open_update_pr", `{"component":"alloy","version":"1.1.0","body":"Alloy 1.1.0 fixes a leak when a log file is rotated."}`},
		{"file_issue", `{"component":"nomad","title":"Upgrade Nomad from 1.0.0 to 1.1.0","body":"Nomad 1.1.0 removes a field that some clients read."}`},
	}
)

// orchestration picks a script by the question, as the model would.
func orchestration(question string) []call {
	switch {
	case strings.Contains(question, "result"):
		return []call{{"maintainer_result", `{}`}}
	case strings.Contains(question, "update"):
		return []call{{"start_update_check", `{}`}}
	default:
		return []call{{"diagnose", `{"question":"why does web restart?"}`}}
	}
}

type message struct{ Role, Content string }

// model follows a script: each tool of the agent in turn, and then an answer that
// quotes the last tool's result.
func model(mux *http.ServeMux) {
	mux.HandleFunc("POST /v1/chat/completions", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Messages []message
			Tools    []struct{ Function struct{ Name string } }
		}
		if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		script := diagnosis
		for _, tool := range in.Tools {
			switch tool.Function.Name {
			case traceQuestion[1].tool:
				script = traceQuestion
			case updateCheck[0].tool:
				script = updateCheck
			case "start_update_check":
				script = orchestration(lastQuestion(in.Messages))
			}
		}
		answer(w, map[string]any{"id": "x", "object": "chat.completion", "model": "fake", "choices": []any{
			map[string]any{"index": 0, "finish_reason": "stop", "message": next(script, in.Messages)},
		}})
	})
	mux.HandleFunc("POST /v1/embeddings", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Input []string }
		if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		data := []any{}
		for i := range in.Input {
			data = append(data, map[string]any{"index": i, "embedding": []float32{1, 0, 0, 0}})
		}
		answer(w, map[string]any{"data": data})
	})
}

func lastQuestion(messages []message) string {
	var question string
	for _, m := range messages {
		if m.Role == "user" {
			question = m.Content
		}
	}
	return question
}

// next returns the reply after the tool results that follow the last question.
func next(script []call, messages []message) map[string]any {
	done, last := 0, ""
	for _, m := range messages {
		switch m.Role {
		case "user":
			done = 0
		case "tool":
			done, last = done+1, m.Content
		}
	}
	if done >= len(script) {
		return map[string]any{"role": "assistant", "content": "Cause: This answer comes from a fake model.\nEvidence: The last tool said: " + strings.TrimSpace(last) + "\nNext step: Nothing."}
	}
	return map[string]any{"role": "assistant", "content": "", "tool_calls": []any{map[string]any{
		"id": "call", "type": "function", "function": map[string]string{"name": script[done].tool, "arguments": script[done].args},
	}}}
}

// hermes prints the reports it gets. Each route has a secret of its own.
func hermes(mux *http.ServeMux) {
	mux.HandleFunc("POST /webhooks/{route}", func(w http.ResponseWriter, r *http.Request) {
		route := r.PathValue("route")
		body, err := io.ReadAll(r.Body)
		if err != nil || !signed(r.Header, body, route) {
			http.Error(w, "no such route, or a wrong signature", http.StatusNotFound)
			return
		}
		var report struct{ Text string }
		if err := json.Unmarshal(body, &report); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		log.Printf("Hermes got a report on %s\n%s", route, report.Text)
		answer(w, map[string]string{"status": "delivered"})
	})
}

func signed(header http.Header, body []byte, route string) bool {
	secret, err := os.ReadFile(filepath.Join("/secrets", filepath.Base(route)))
	if err != nil {
		log.Print(err)
		return false
	}
	sum := hmac.New(sha256.New, bytes.TrimSpace(secret))
	fmt.Fprintf(sum, "%s.%s.%s", header.Get("webhook-id"), header.Get("webhook-timestamp"), body)
	return hmac.Equal([]byte(header.Get("webhook-signature")), []byte("v1,"+base64.StdEncoding.EncodeToString(sum.Sum(nil))))
}
