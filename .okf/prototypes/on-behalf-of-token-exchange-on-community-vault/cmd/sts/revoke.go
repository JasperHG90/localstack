package main

import (
	"log"
	"net/http"
	"strings"
	"time"

	"obo-spike/internal/jwks"
)

// revoke is RFC 7009. Only the agent holding a token may revoke it: the
// token's audience is that agent, or the agent is its current actor.
func (s *server) revoke(r *http.Request) error {
	name, _, err := s.verifyActor(r.PostForm.Get("actor_token"))
	if err != nil {
		return err
	}
	var m minted
	if _, err := jwks.VerifyWith(r.PostForm.Get("token"), s.cfg.Issuer, s.keys.key, &m); err != nil {
		// RFC 7009 2.2: an invalid token is not an error for the caller.
		return nil
	}
	holder := m.Aud == agentAudPrefix+name || (m.Act != nil && m.Act.Sub == name)
	if !holder {
		return bad("unauthorized_client", "%s does not hold this token", name)
	}
	log.Printf("revoke jti=%s by=%s grant=%v", m.Jti, name, len(m.Anc) == 0)
	return s.store.revokeJTI(m.Jti)
}

// introspect is RFC 7662. The caller proves which service it is with its own
// Vault identity token, and learns about a token only if that token was
// issued to it.
func (s *server) introspect(r *http.Request) (map[string]any, error) {
	bearer, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	if !ok {
		return nil, bad("invalid_client", "missing bearer")
	}
	var sc struct {
		Service string `json:"service"`
	}
	std, err := s.actors.Verify(bearer, s.cfg.ActorIssuer, &sc)
	if err != nil || !std.Audience.Contains(s.cfg.ActorAudience) || sc.Service == "" {
		return nil, bad("invalid_client", "service token")
	}
	inactive := map[string]any{"active": false}
	var m minted
	if _, err := jwks.VerifyWith(r.PostForm.Get("token"), s.cfg.Issuer, s.keys.key, &m); err != nil {
		return inactive, nil
	}
	// VerifyWith allows 30 s of clock skew; an answer about liveness allows none.
	if m.Aud != sc.Service || time.Now().Unix() >= m.Exp {
		return inactive, nil
	}
	why, err := s.store.revoked(&m)
	if err != nil {
		return nil, err
	}
	if why != "" {
		log.Printf("introspect inactive jti=%s: %s", m.Jti, why)
		return inactive, nil
	}
	return map[string]any{
		"active": true, "sub": m.Sub, "aud": m.Aud, "scope": m.Scope, "exp": m.Exp,
		"iat": m.Iat, "jti": m.Jti, "act": m.Act, "groups": m.Groups,
		"token_type": "Bearer", "iss": m.Iss,
	}, nil
}
