// sts: an RFC 8693 token-exchange service for on-behalf-of calls, on
// Community Vault. Vault holds the signing key (Transit), the sign-in
// (OIDC provider), the agents' identities (identity tokens) and the
// service's memory (KV). This process holds no secret of its own.
package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"strings"

	"obo-spike/internal/jwks"
)

type agent struct {
	Client    string              `json:"client"`    // Vault OIDC client name
	Audiences map[string][]string `json:"audiences"` // audience -> scopes it may ask for

	clientID, clientSecret string // read from Vault at start
}

type config struct {
	Issuer          string            `json:"issuer"`
	Listen          string            `json:"listen"`
	VaultAddr       string            `json:"vault_addr"`
	VaultUI         string            `json:"vault_ui"`
	Provider        string            `json:"provider"`
	TransitMount    string            `json:"transit_mount"`
	TransitKey      string            `json:"transit_key"`
	KVMount         string            `json:"kv_mount"`
	SubjectIssuer   string            `json:"subject_issuer"`
	ActorIssuer     string            `json:"actor_issuer"`
	ActorAudience   string            `json:"actor_audience"`
	TTLSeconds      int               `json:"ttl_seconds"`
	GrantTTLSeconds int               `json:"grant_ttl_seconds"`
	MaxChain        int               `json:"max_chain"`
	KeyCacheSeconds int               `json:"key_cache_seconds"`
	Agents          map[string]*agent `json:"agents"`
}

// Every URL must be HTTPS. vault_addr too: client secrets, codes and ID
// tokens cross it.
func (c *config) check() error {
	for name, u := range map[string]string{"issuer": c.Issuer, "vault_addr": c.VaultAddr, "vault_ui": c.VaultUI, "subject_issuer": c.SubjectIssuer, "actor_issuer": c.ActorIssuer} {
		if !strings.HasPrefix(u, "https://") {
			return fmt.Errorf("%s must be https, got %q", name, u)
		}
	}
	return nil
}

type server struct {
	cfg      config
	vault    *vaultClient
	keys     *transitKeys
	store    *store
	subjects *jwks.Remote
	actors   *jwks.Remote
	devices  *devices
}

// resolveClients reads each agent's OIDC client from Vault, so neither the
// config file nor the agent holds the client secret.
func (s *server) resolveClients() error {
	for name, ag := range s.cfg.Agents {
		var out struct {
			Data struct {
				ClientID     string `json:"client_id"`
				ClientSecret string `json:"client_secret"`
			} `json:"data"`
		}
		if err := s.vault.do("GET", "identity/oidc/client/"+ag.Client, nil, &out); err != nil {
			return fmt.Errorf("agent %s: client %s: %w", name, ag.Client, err)
		}
		ag.clientID, ag.clientSecret = out.Data.ClientID, out.Data.ClientSecret
	}
	return nil
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

// form wraps a POST endpoint: parse the form, map errors to OAuth replies.
func form(fn func(*http.Request) (map[string]any, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if err := r.ParseForm(); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid_request"})
			return
		}
		resp, err := fn(r)
		var oe *oauthError
		switch {
		case errors.As(err, &oe):
			log.Printf("refused: %v", oe)
			status := http.StatusBadRequest
			if oe.code == "invalid_client" || oe.code == "unauthorized_client" {
				status = http.StatusUnauthorized
			}
			writeJSON(w, status, map[string]string{"error": oe.code, "error_description": oe.desc})
		case err != nil:
			log.Printf("error: %v", err)
			writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "server_error"})
		default:
			writeJSON(w, http.StatusOK, resp)
		}
	}
}

func (s *server) token(r *http.Request) (map[string]any, error) {
	switch r.PostForm.Get("grant_type") {
	case grantTokenExchange:
		m, err := s.tokenExchange(r)
		if err != nil {
			return nil, err
		}
		return s.issue(m)
	case grantDeviceCode:
		return s.pollDevice(r)
	default:
		return nil, bad("unsupported_grant_type", "token exchange or device code only")
	}
}

func main() {
	b, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	var cfg config
	if err := json.Unmarshal(b, &cfg); err != nil {
		log.Fatal(err)
	}
	if err := cfg.check(); err != nil {
		log.Fatal(err)
	}
	vc := &vaultClient{addr: cfg.VaultAddr, tokenFile: os.Getenv("VAULT_TOKEN_FILE")}
	s := &server{
		cfg:      cfg,
		vault:    vc,
		keys:     &transitKeys{vault: vc, mount: cfg.TransitMount, name: cfg.TransitKey, cacheSeconds: cfg.KeyCacheSeconds},
		store:    &store{vault: vc, mount: cfg.KVMount},
		subjects: &jwks.Remote{URL: cfg.SubjectIssuer + "/.well-known/keys"},
		actors:   &jwks.Remote{URL: cfg.ActorIssuer + "/.well-known/keys"},
		devices:  newDevices(),
	}
	if err := s.keys.refresh(true); err != nil {
		log.Fatal(err)
	}
	if err := s.resolveClients(); err != nil {
		log.Fatal(err)
	}

	mux := http.NewServeMux()
	mux.HandleFunc("POST /token", form(s.token))
	mux.HandleFunc("POST /device/authorize", form(s.deviceAuthorize))
	mux.HandleFunc("POST /introspect", form(s.introspect))
	mux.HandleFunc("POST /revoke", form(func(r *http.Request) (map[string]any, error) {
		return map[string]any{}, s.revoke(r)
	}))
	mux.HandleFunc("GET /consent", s.consentShow)
	mux.HandleFunc("POST /consent", s.consentStart)
	mux.HandleFunc("GET /callback", s.callback)
	mux.HandleFunc("GET /.well-known/jwks.json", func(w http.ResponseWriter, r *http.Request) {
		set, err := s.keys.jwks()
		if err != nil {
			writeJSON(w, http.StatusBadGateway, map[string]string{"error": "server_error"})
			return
		}
		writeJSON(w, http.StatusOK, set)
	})
	mux.HandleFunc("GET /.well-known/oauth-authorization-server", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{
			"issuer":                        cfg.Issuer,
			"jwks_uri":                      cfg.Issuer + "/.well-known/jwks.json",
			"token_endpoint":                cfg.Issuer + "/token",
			"device_authorization_endpoint": cfg.Issuer + "/device/authorize",
			"revocation_endpoint":           cfg.Issuer + "/revoke",
			"introspection_endpoint":        cfg.Issuer + "/introspect",
			"grant_types_supported":         []string{grantTokenExchange, grantDeviceCode},
		})
	})
	log.Printf("sts listening on %s as %s", cfg.Listen, cfg.Issuer)
	log.Fatal(http.ListenAndServe(cfg.Listen, mux))
}
