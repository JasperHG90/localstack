// Package jwks verifies JWTs against a remote JWKS, refetching on an unknown kid.
package jwks

import (
	"encoding/json"
	"fmt"
	"net/http"
	"sync"
	"time"

	"github.com/go-jose/go-jose/v4"
	"github.com/go-jose/go-jose/v4/jwt"
)

var Algs = []jose.SignatureAlgorithm{jose.RS256, jose.ES256, jose.EdDSA}

type Remote struct {
	URL     string
	mu      sync.Mutex
	set     jose.JSONWebKeySet
	fetched time.Time
}

func (r *Remote) key(kid string) (*jose.JSONWebKey, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if k := r.set.Key(kid); len(k) > 0 {
		return &k[0], nil
	}
	if time.Since(r.fetched) < 5*time.Second {
		return nil, fmt.Errorf("unknown kid %q", kid)
	}
	resp, err := http.Get(r.URL)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	var set jose.JSONWebKeySet
	if err := json.NewDecoder(resp.Body).Decode(&set); err != nil {
		return nil, fmt.Errorf("decode jwks %s: %w", r.URL, err)
	}
	r.set, r.fetched = set, time.Now()
	if k := r.set.Key(kid); len(k) > 0 {
		return &k[0], nil
	}
	return nil, fmt.Errorf("unknown kid %q", kid)
}

// Verify checks signature, issuer and time claims, and decodes extra claims into out.
// The caller checks the audience.
func (r *Remote) Verify(raw, issuer string, out any) (*jwt.Claims, error) {
	return VerifyWith(raw, issuer, r.key, out)
}

func VerifyWith(raw, issuer string, keyFor func(string) (*jose.JSONWebKey, error), out any) (*jwt.Claims, error) {
	tok, err := jwt.ParseSigned(raw, Algs)
	if err != nil {
		return nil, err
	}
	key, err := keyFor(tok.Headers[0].KeyID)
	if err != nil {
		return nil, err
	}
	var std jwt.Claims
	if err := tok.Claims(key.Key, &std, out); err != nil {
		return nil, err
	}
	if err := std.ValidateWithLeeway(jwt.Expected{Issuer: issuer, Time: time.Now()}, 30*time.Second); err != nil {
		return nil, err
	}
	return &std, nil
}

// Issuer reads iss without verifying, to pick which verifier applies.
func Issuer(raw string) (string, error) {
	tok, err := jwt.ParseSigned(raw, Algs)
	if err != nil {
		return "", err
	}
	var std jwt.Claims
	if err := tok.UnsafeClaimsWithoutVerification(&std); err != nil {
		return "", err
	}
	return std.Issuer, nil
}
