package main

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"time"
)

// Everything the service must remember lives in a KV v2 mount, so any
// number of copies can run and a restart loses nothing but pending device
// logins. Paths under the mount, and who writes them:
//
//	used/<sha256 of header.payload>      service: an ID token already traded
//	granted/<person>/<agent>             service: the person consented
//	revoked/consent/<person>/<agent>     the person: consent withdrawn
//	revoked/agent/<agent>                an operator: agent turned off
//	revoked/jti/<jti>                    service, on /revoke: one token and all below it
//
// Every time used below is the one Vault stamps on the record's latest
// version (metadata.created_time), never a value the writer supplies: a
// person's slow clock must not let a withdrawal miss a recent grant.
type store struct {
	vault *vaultClient
	mount string
}

// markUsed records an ID token as traded. The key is the hash of the signed
// part only: base64url lets one signature be spelled several ways, and a
// hash of the whole string would treat each spelling as a new token.
//
// The policy grants create but not update on used/*, so Vault refuses to
// overwrite a marker (403). Two requests can both pass that check before
// either writes; cas=0 then fails the second one (400 check-and-set).
// Either refusal means "already used".
func (s *store) markUsed(rawIDToken string, exp int64) (fresh bool, err error) {
	signed := rawIDToken[:strings.LastIndex(rawIDToken, ".")]
	sum := sha256.Sum256([]byte(signed))
	path := s.mount + "/data/used/" + hex.EncodeToString(sum[:])
	err = s.vault.do("POST", path, map[string]any{
		"options": map[string]int{"cas": 0},
		"data":    map[string]int64{"exp": exp},
	}, nil)
	var ve *vaultError
	switch {
	case err == nil:
		return true, nil
	case errors.As(err, &ve) && ve.status == 400 && strings.Contains(strings.Join(ve.errs, " "), "check-and-set"):
		return false, nil
	case errors.As(err, &ve) && ve.status == 403:
		// A 403 is "exists" only if the marker is there; otherwise the
		// policy is wrong and the caller should see the error.
		if rerr := s.vault.do("GET", path, nil, nil); rerr == nil {
			return false, nil
		}
	}
	return false, err
}

// writtenAt is when Vault stored the record's latest version, in unix
// seconds; ok is false if there is no record.
func (s *store) writtenAt(path string) (int64, bool, error) {
	var out struct {
		Data struct {
			Metadata struct {
				CreatedTime time.Time `json:"created_time"`
			} `json:"metadata"`
		} `json:"data"`
	}
	err := s.vault.do("GET", s.mount+"/data/"+path, nil, &out)
	if errors.Is(err, errNotFound) {
		return 0, false, nil
	}
	if err != nil {
		return 0, false, err
	}
	if out.Data.Metadata.CreatedTime.IsZero() {
		return 0, false, fmt.Errorf("%s: no created_time", path)
	}
	return out.Data.Metadata.CreatedTime.Unix(), true, nil
}

func (s *store) exists(path string) (bool, error) {
	err := s.vault.do("GET", s.mount+"/data/"+path, nil, nil)
	if errors.Is(err, errNotFound) {
		return false, nil
	}
	return err == nil, err
}

func (s *store) recordConsent(person, agent string) error {
	return s.vault.do("POST", s.mount+"/data/granted/"+person+"/"+agent, map[string]any{
		"data": map[string]bool{"granted": true},
	}, nil)
}

func (s *store) revokeJTI(jti string) error {
	return s.vault.do("POST", s.mount+"/data/revoked/jti/"+jti, map[string]any{
		"data": map[string]bool{"revoked": true},
	}, nil)
}

// signInRefused says why a fresh sign-in may not become a grant: the agent
// is turned off, or the person withdrew consent after this ID token was
// issued (a stale ID token from before the withdrawal).
func (s *store) signInRefused(person, agent string, idIat int64) (string, error) {
	if off, err := s.exists("revoked/agent/" + agent); err != nil || off {
		return "agent " + agent + " is turned off", err
	}
	at, ok, err := s.writtenAt("revoked/consent/" + person + "/" + agent)
	if err != nil {
		return "", err
	}
	if ok && at >= idIat {
		return "consent for " + agent + " withdrawn after this sign-in", nil
	}
	return "", nil
}

// chainDead checks every agent in a chain against the person's consent.
// Each agent needs a consent record of its own. A withdrawal kills a token
// if it came after the grant the token descends from, or after the
// agent's latest consent: signing in to hermes again does not undo a
// withdrawal for agent-b, and signing in to agent-b again does not revive
// tokens from before the withdrawal.
func (s *store) chainDead(person string, grantIat int64, agents []string) (string, error) {
	for _, a := range agents {
		if off, err := s.exists("revoked/agent/" + a); err != nil || off {
			return "agent " + a + " is turned off", err
		}
		grantedAt, ok, err := s.writtenAt("granted/" + person + "/" + a)
		if err != nil {
			return "", err
		}
		if !ok {
			return "the person never consented to " + a, nil
		}
		withdrawn, ok, err := s.writtenAt("revoked/consent/" + person + "/" + a)
		if err != nil {
			return "", err
		}
		if ok && withdrawn >= min(grantIat, grantedAt) {
			return "consent for " + a + " withdrawn", nil
		}
	}
	return "", nil
}

// revoked returns why a token this service issued is no longer good, or "".
func (s *store) revoked(m *minted) (string, error) {
	for _, id := range append([]string{m.Jti}, m.Anc...) {
		if hit, err := s.exists("revoked/jti/" + id); err != nil || hit {
			return "token " + id + " revoked", err
		}
	}
	return s.chainDead(m.Sub, m.GrantIat, m.Act.chain())
}
