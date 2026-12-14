// mockapi: a service that accepts only OBO tokens and checks both identities.
// With ?live=1 it also asks the token service whether the token was revoked.
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"slices"
	"strings"

	"obo-spike/internal/jwks"
)

type actor struct {
	Sub string `json:"sub"`
	Act *actor `json:"act,omitempty"`
}

type claims struct {
	Scope  string   `json:"scope"`
	Groups []string `json:"groups"`
	Act    *actor   `json:"act"`
}

func main() {
	issuer, audience := os.Getenv("STS_ISSUER"), os.Getenv("AUDIENCE")
	agents := strings.Split(os.Getenv("ALLOWED_AGENTS"), ",")
	if !strings.HasPrefix(issuer, "https://") {
		log.Fatalf("STS_ISSUER must be https, got %q", issuer)
	}
	keys := &jwks.Remote{URL: issuer + "/.well-known/jwks.json"}

	// stillActive asks /introspect (RFC 7662), proving who this service is
	// with its own Vault identity token.
	stillActive := func(raw string) (bool, error) {
		self, err := os.ReadFile(os.Getenv("SERVICE_TOKEN_FILE"))
		if err != nil {
			return false, err
		}
		req, _ := http.NewRequest("POST", issuer+"/introspect", strings.NewReader(url.Values{"token": {raw}}.Encode()))
		req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
		req.Header.Set("Authorization", "Bearer "+strings.TrimSpace(string(self)))
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			return false, err
		}
		defer resp.Body.Close()
		if resp.StatusCode != http.StatusOK {
			return false, fmt.Errorf("introspect: %s", resp.Status)
		}
		var out struct{ Active bool }
		if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
			return false, err
		}
		return out.Active, nil
	}

	deny := func(w http.ResponseWriter, status int, why string) {
		log.Printf("deny %d: %s", status, why)
		http.Error(w, why, status)
	}
	http.HandleFunc("GET /whoami", func(w http.ResponseWriter, r *http.Request) {
		raw, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
		if !ok {
			deny(w, http.StatusUnauthorized, "no bearer token")
			return
		}
		var c claims
		std, err := keys.Verify(raw, issuer, &c)
		if err != nil {
			deny(w, http.StatusUnauthorized, err.Error())
			return
		}
		if !std.Audience.Contains(audience) {
			deny(w, http.StatusUnauthorized, "wrong audience")
			return
		}
		if std.Subject == "" || c.Act == nil {
			deny(w, http.StatusForbidden, "not an on-behalf-of token")
			return
		}
		if !slices.Contains(agents, c.Act.Sub) {
			deny(w, http.StatusForbidden, "agent "+c.Act.Sub+" not allowed")
			return
		}
		if !slices.Contains(strings.Fields(c.Scope), "read") {
			deny(w, http.StatusForbidden, "missing scope read")
			return
		}
		if r.URL.Query().Get("live") == "1" {
			active, err := stillActive(raw)
			if err != nil {
				deny(w, http.StatusBadGateway, "introspection failed: "+err.Error())
				return
			}
			if !active {
				deny(w, http.StatusUnauthorized, "token revoked")
				return
			}
		}
		var chain []string
		for a := c.Act; a != nil; a = a.Act {
			chain = append(chain, a.Sub)
		}
		log.Printf("allow person=%s chain=%v", std.Subject, chain)
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"person": std.Subject, "groups": c.Groups, "chain": chain, "scope": c.Scope})
	})
	log.Fatal(http.ListenAndServe(os.Getenv("LISTEN"), nil))
}
