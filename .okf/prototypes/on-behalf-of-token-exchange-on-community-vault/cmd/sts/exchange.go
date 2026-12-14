package main

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"log"
	"maps"
	"net/http"
	"slices"
	"strings"
	"time"

	"obo-spike/internal/jwks"
)

const (
	grantTokenExchange = "urn:ietf:params:oauth:grant-type:token-exchange"
	grantDeviceCode    = "urn:ietf:params:oauth:grant-type:device_code"
	tokenTypeJWT       = "urn:ietf:params:oauth:token-type:jwt"
	agentAudPrefix     = "agent:"
)

// actor is RFC 8693's act claim: the current actor, with earlier ones nested.
type actor struct {
	Sub string `json:"sub"`
	Act *actor `json:"act,omitempty"`
}

func (a *actor) chain() []string {
	var out []string
	for ; a != nil; a = a.Act {
		out = append(out, a.Sub)
	}
	return out
}

// reach maps an audience to the scopes a token may still be traded for there.
type reach map[string][]string

// minted is every token this service issues. A grant is a token addressed
// to the agent itself ("agent:<name>"), with a long lifetime.
type minted struct {
	Iss    string   `json:"iss"`
	Sub    string   `json:"sub"` // the person's Vault entity id
	Aud    string   `json:"aud"`
	Iat    int64    `json:"iat"`
	Nbf    int64    `json:"nbf"`
	Exp    int64    `json:"exp"`
	Jti    string   `json:"jti"`
	Scope  string   `json:"scope"` // scopes at aud
	Groups []string `json:"groups,omitempty"`
	Act    *actor   `json:"act"`
	// Only on tokens addressed to an agent: what the holder may still reach.
	// Each hop can narrow it and never widen it.
	Allow reach `json:"allow,omitempty"`
	// When the grant this token descends from was made, and the jtis of that
	// grant and every token between it and this one. Revoking any of them
	// revokes this token.
	GrantIat int64    `json:"giat"`
	Anc      []string `json:"anc,omitempty"`
}

type idClaims struct {
	Groups []string `json:"groups"`
	Nonce  string   `json:"nonce"`
}

type oauthError struct {
	code, desc string
}

func (e *oauthError) Error() string { return e.code + ": " + e.desc }

func bad(code, format string, args ...any) error {
	return &oauthError{code, fmt.Sprintf(format, args...)}
}

func errOr(err, otherwise error) error {
	if err != nil {
		return err
	}
	return otherwise
}

func newID() string {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return hex.EncodeToString(b)
}

// verifyActor checks the agent's own Vault identity token. Vault policy
// decides who may read identity/oidc/token/agent-<name>, and only the key
// whose allowed_client_ids lists actor_audience can sign one this accepts,
// so the agent claim that role's template writes is trustworthy.
func (s *server) verifyActor(raw string) (string, *agent, error) {
	if raw == "" {
		return "", nil, bad("invalid_request", "missing actor_token")
	}
	var ac struct {
		Agent string `json:"agent"`
	}
	std, err := s.actors.Verify(raw, s.cfg.ActorIssuer, &ac)
	if err != nil {
		return "", nil, bad("invalid_request", "actor_token: %v", err)
	}
	if !std.Audience.Contains(s.cfg.ActorAudience) {
		return "", nil, bad("invalid_request", "actor_token audience")
	}
	ag, ok := s.cfg.Agents[ac.Agent]
	if !ok {
		return "", nil, bad("invalid_request", "unknown agent %q", ac.Agent)
	}
	return ac.Agent, ag, nil
}

// grantFromIDToken is the only door from a person's sign-in into this
// service. It runs once per ID token, records that the person consented to
// this agent, and yields a grant for it.
func (s *server) grantFromIDToken(raw, name string, ag *agent, nonce string) (*minted, error) {
	var ic idClaims
	std, err := s.subjects.Verify(raw, s.cfg.SubjectIssuer, &ic)
	if err != nil {
		return nil, bad("invalid_grant", "subject_token: %v", err)
	}
	// The person signed in to this agent's client. Another agent holding
	// the same ID token gets nothing.
	if !std.Audience.Contains(ag.clientID) {
		return nil, bad("invalid_grant", "subject_token was issued to another client")
	}
	if nonce != "" && ic.Nonce != nonce {
		return nil, bad("invalid_grant", "nonce mismatch")
	}
	person := std.Subject
	if why, err := s.store.signInRefused(person, name, std.IssuedAt.Time().Unix()); err != nil || why != "" {
		return nil, errOr(err, bad("invalid_grant", "%s", why))
	}
	fresh, err := s.store.markUsed(raw, std.Expiry.Time().Unix())
	if err != nil {
		return nil, err
	}
	if !fresh {
		return nil, bad("invalid_grant", "subject_token already used")
	}
	if err := s.store.recordConsent(person, name); err != nil {
		return nil, err
	}
	now := time.Now().Unix()
	return &minted{
		Iss: s.cfg.Issuer, Sub: person, Aud: agentAudPrefix + name,
		Iat: now, Nbf: now, Exp: now + int64(s.cfg.GrantTTLSeconds), Jti: newID(),
		Groups: ic.Groups, Act: &actor{Sub: name},
		Allow: maps.Clone(reach(ag.Audiences)), GrantIat: now,
	}, nil
}

func intersect(a, b []string) []string {
	var out []string
	for _, x := range a {
		if slices.Contains(b, x) {
			out = append(out, x)
		}
	}
	return out
}

// exchangeOwn trades a token this service issued (a grant, or a token
// another agent passed on) for a short token to one audience.
func (s *server) exchangeOwn(raw, name string, ag *agent, aud string, asked []string) (*minted, error) {
	var sc minted
	std, err := jwks.VerifyWith(raw, s.cfg.Issuer, s.keys.key, &sc)
	if err != nil {
		return nil, bad("invalid_grant", "subject_token: %v", err)
	}
	if !std.Audience.Contains(agentAudPrefix + name) {
		return nil, bad("invalid_grant", "subject_token was issued to another agent")
	}
	if why, err := s.store.revoked(&sc); err != nil || why != "" {
		return nil, errOr(err, bad("invalid_grant", "%s", why))
	}

	// What may be asked for is what this agent may ask for AND what the
	// token still reaches. A later agent never reaches an API, or a scope,
	// that an earlier one in the chain could not.
	mine, ok := ag.Audiences[aud]
	if !ok {
		return nil, bad("invalid_target", "%s may not call %s", name, aud)
	}
	held, ok := sc.Allow[aud]
	if !ok {
		return nil, bad("invalid_target", "the subject token does not reach %s", aud)
	}
	both := intersect(mine, held)
	scopes := asked
	if len(scopes) == 0 {
		scopes = both
	}
	if len(scopes) == 0 {
		return nil, bad("invalid_scope", "no scope at %s is both allowed and held", aud)
	}
	for _, sp := range scopes {
		if !slices.Contains(both, sp) {
			return nil, bad("invalid_scope", "%s may not get %s at %s here", name, sp, aud)
		}
	}

	// An agent spending its own grant does not add a hop; an agent spending
	// a token another agent passed it does.
	chain := sc.Act
	if chain != nil && chain.Sub == name {
		chain = chain.Act
	}
	act := &actor{Sub: name, Act: chain}
	if len(act.chain()) > s.cfg.MaxChain {
		return nil, bad("invalid_grant", "delegation chain longer than %d", s.cfg.MaxChain)
	}
	// The subject token's chain was checked above; the agent calling now is
	// new to it. A turned-off or withdrawn agent must not trade a token it
	// was handed before that happened.
	if why, err := s.store.chainDead(sc.Sub, sc.GrantIat, []string{name}); err != nil || why != "" {
		return nil, errOr(err, bad("invalid_grant", "%s", why))
	}

	now := time.Now().Unix()
	out := &minted{
		Iss: s.cfg.Issuer, Sub: sc.Sub, Aud: aud,
		Iat: now, Nbf: now, Exp: min(now+int64(s.cfg.TTLSeconds), sc.Exp), Jti: newID(),
		Scope: strings.Join(scopes, " "), Groups: sc.Groups, Act: act,
		GrantIat: sc.GrantIat, Anc: append(slices.Clone(sc.Anc), sc.Jti),
	}

	// Passing the token to another agent: that agent needs the person's own
	// consent, and may reach only what this token reaches, narrowed by this
	// agent's own list and by the scopes chosen for the hand-over.
	if next, ok := strings.CutPrefix(aud, agentAudPrefix); ok {
		if _, known := s.cfg.Agents[next]; !known {
			return nil, bad("invalid_target", "unknown agent %q", next)
		}
		if why, err := s.store.chainDead(sc.Sub, sc.GrantIat, []string{next}); err != nil || why != "" {
			return nil, errOr(err, bad("invalid_target", "%s", why))
		}
		out.Allow = reach{}
		for a, sp := range sc.Allow {
			if a == aud {
				continue
			}
			if narrowed := intersect(intersect(sp, ag.Audiences[a]), scopes); len(narrowed) > 0 {
				out.Allow[a] = narrowed
			}
		}
	}
	return out, nil
}

func (s *server) tokenExchange(r *http.Request) (*minted, error) {
	f := r.PostForm
	for _, p := range []string{"subject_token", "subject_token_type", "audience"} {
		if f.Get(p) == "" {
			return nil, bad("invalid_request", "missing %s", p)
		}
	}
	if len(f["audience"]) != 1 {
		return nil, bad("invalid_target", "exactly one audience")
	}
	name, ag, err := s.verifyActor(f.Get("actor_token"))
	if err != nil {
		return nil, err
	}
	raw, aud := f.Get("subject_token"), f.Get("audience")
	iss, err := jwks.Issuer(raw)
	if err != nil {
		return nil, bad("invalid_grant", "subject_token: %v", err)
	}
	switch iss {
	case s.cfg.SubjectIssuer:
		if aud != agentAudPrefix+name {
			return nil, bad("invalid_target", "an ID token trades only for a grant, audience %s%s", agentAudPrefix, name)
		}
		return s.grantFromIDToken(raw, name, ag, "")
	case s.cfg.Issuer:
		return s.exchangeOwn(raw, name, ag, aud, strings.Fields(f.Get("scope")))
	default:
		return nil, bad("invalid_grant", "untrusted subject_token issuer %q", iss)
	}
}

func (s *server) issue(m *minted) (map[string]any, error) {
	tok, err := s.keys.sign(m)
	if err != nil {
		return nil, err
	}
	log.Printf("issued person=%s chain=%v aud=%s scope=%q exp_in=%ds anc=%d", m.Sub, m.Act.chain(), m.Aud, m.Scope, m.Exp-m.Iat, len(m.Anc))
	return map[string]any{
		"access_token":      tok,
		"issued_token_type": tokenTypeJWT,
		"token_type":        "Bearer",
		"expires_in":        m.Exp - time.Now().Unix(),
		"scope":             m.Scope,
	}, nil
}
