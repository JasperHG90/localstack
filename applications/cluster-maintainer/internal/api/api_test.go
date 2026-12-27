package api_test

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

func TestTokenIsReadAgainAndStaysOffRedirects(t *testing.T) {
	var seen []string
	other := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { t.Error("followed a redirect") }))
	defer other.Close()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen = append(seen, r.Header.Get("X-Nomad-Token"))
		http.Redirect(w, r, other.URL, http.StatusFound)
	}))
	defer srv.Close()
	file := testkit.TokenFile(t, "one")
	target := api.New(srv.URL, api.TokenClient("X-Nomad-Token", "", file, time.Second))
	target.Get(context.Background(), "/", nil)
	os.WriteFile(file, []byte("two"), 0o600)
	if _, err := target.Get(context.Background(), "/", nil); err == nil {
		t.Error("a redirect passed for an answer")
	}
	if strings.Join(seen, ",") != "one,two" {
		t.Errorf("tokens sent: %v", seen)
	}
}

func TestOnlyTheGatewayHearsTheSession(t *testing.T) {
	var seen []string
	srv := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		seen = append(seen, r.Header.Get("Authorization")+"|"+r.Header.Get("x-session-id"))
	}))
	defer srv.Close()
	file := testkit.TokenFile(t, "one")
	ctx := api.WithSession(context.Background(), "talk")
	for _, client := range []*http.Client{
		api.GatewayClient(file, time.Second),
		api.TokenClient("Authorization", "Bearer ", file, time.Second),
	} {
		if _, err := api.New(srv.URL, client).Get(ctx, "/", nil); err != nil {
			t.Fatal(err)
		}
	}
	if strings.Join(seen, ",") != "Bearer one|talk,Bearer one|" {
		t.Errorf("sent: %v", seen)
	}
}
