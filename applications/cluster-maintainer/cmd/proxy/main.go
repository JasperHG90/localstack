// proxy is the only way out for one sandboxed program. It listens on a Unix socket
// and passes HTTPS and plain HTTP to the hosts in ALLOWED_HOSTS, and to no other.
package main

import (
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log/slog"
	"net"
	"net/http"
	"net/http/httputil"
	"os"
	"strings"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/settings"
)

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))
	if err := run(); err != nil {
		slog.Error("stopped", "error", err)
		os.Exit(1)
	}
}

func run() error {
	env, err := settings.Load(os.Getenv, settings.Names{Required: []string{"PROXY_SOCKET", "ALLOWED_HOSTS"}})
	if err != nil {
		return err
	}
	allowed, err := parseHosts(env["ALLOWED_HOSTS"])
	if err != nil {
		return err
	}
	// A socket left by an earlier run would make the listen fail.
	if err := os.Remove(env["PROXY_SOCKET"]); err != nil && !errors.Is(err, fs.ErrNotExist) {
		return err
	}
	listener, err := net.Listen("unix", env["PROXY_SOCKET"])
	if err != nil {
		return err
	}
	slog.Info("started", "socket", env["PROXY_SOCKET"], "allowed", env["ALLOWED_HOSTS"])
	return (&http.Server{Handler: newProxy(allowed), ReadHeaderTimeout: 5 * time.Second}).Serve(listener)
}

// hosts holds each allowed host:port.
type hosts map[string]bool

// parseHosts reads host:port entries joined by commas.
func parseHosts(list string) (hosts, error) {
	allowed := hosts{}
	for _, entry := range strings.Split(list, ",") {
		host, port, err := net.SplitHostPort(strings.TrimSpace(entry))
		if err != nil || host == "" || port == "" {
			return nil, fmt.Errorf("ALLOWED_HOSTS: %q is not host:port", entry)
		}
		allowed[net.JoinHostPort(strings.ToLower(host), port)] = true
	}
	return allowed, nil
}

func newProxy(allowed hosts) http.Handler {
	dialer := &net.Dialer{Timeout: 10 * time.Second}
	plain := &httputil.ReverseProxy{
		Rewrite:       func(r *httputil.ProxyRequest) { r.Out.Host = r.Out.URL.Host },
		Transport:     &http.Transport{DialContext: dialer.DialContext, IdleConnTimeout: time.Minute},
		FlushInterval: -1,
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		target := r.Host
		if r.Method != http.MethodConnect {
			if r.URL.Scheme != "http" {
				http.Error(w, "send plain HTTP with its full address, or CONNECT", http.StatusBadRequest)
				return
			}
			if target = r.URL.Host; r.URL.Port() == "" {
				target = net.JoinHostPort(r.URL.Hostname(), "80")
			}
		}
		if !allowed[strings.ToLower(target)] {
			slog.Warn("refused", "target", target)
			http.Error(w, target+" is not an allowed host", http.StatusForbidden)
			return
		}
		if r.Method == http.MethodConnect {
			tunnel(w, dialer, target)
			return
		}
		plain.ServeHTTP(w, r)
	})
}

func tunnel(w http.ResponseWriter, dialer *net.Dialer, target string) {
	upstream, err := dialer.Dial("tcp", target)
	if err != nil {
		slog.Error("not reached", "target", target, "error", err)
		http.Error(w, "the host was not reached", http.StatusBadGateway)
		return
	}
	defer upstream.Close()
	client, buffered, err := http.NewResponseController(w).Hijack()
	if err != nil {
		slog.Error("no tunnel", "target", target, "error", err)
		return
	}
	defer client.Close()
	if _, err := io.WriteString(client, "HTTP/1.1 200 Connection established\r\n\r\n"); err != nil {
		return
	}
	// When either side ends, both connections close, which ends the other copy.
	done := make(chan struct{}, 2)
	go func() { _, _ = io.Copy(upstream, buffered); done <- struct{}{} }()
	go func() { _, _ = io.Copy(client, upstream); done <- struct{}{} }()
	<-done
}
