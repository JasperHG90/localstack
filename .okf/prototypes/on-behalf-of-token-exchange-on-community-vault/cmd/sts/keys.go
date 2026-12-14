package main

import (
	"crypto/ecdsa"
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/go-jose/go-jose/v4"
)

// transitKeys signs with a Vault Transit key and publishes its public halves.
// The private key never leaves Vault.
type transitKeys struct {
	vault        *vaultClient
	mount, name  string
	cacheSeconds int

	mu     sync.Mutex
	set    jose.JSONWebKeySet
	latest int
	read   time.Time
}

func kid(version int) string { return fmt.Sprintf("obo-v%d", version) }

// refresh reads every key version Vault still holds, so a token signed
// before a rotation keeps verifying until it expires.
func (k *transitKeys) refresh(force bool) error {
	k.mu.Lock()
	defer k.mu.Unlock()
	if !force && k.latest > 0 && time.Since(k.read) < time.Duration(k.cacheSeconds)*time.Second {
		return nil
	}
	var out struct {
		Data struct {
			LatestVersion int `json:"latest_version"`
			Keys          map[string]struct {
				PublicKey string `json:"public_key"`
			} `json:"keys"`
		} `json:"data"`
	}
	if err := k.vault.do("GET", k.mount+"/keys/"+k.name, nil, &out); err != nil {
		return err
	}
	var set jose.JSONWebKeySet
	for v, key := range out.Data.Keys {
		n, err := strconv.Atoi(v)
		if err != nil {
			return err
		}
		block, _ := pem.Decode([]byte(key.PublicKey))
		if block == nil {
			return fmt.Errorf("key version %d: no PEM", n)
		}
		pub, err := x509.ParsePKIXPublicKey(block.Bytes)
		if err != nil {
			return err
		}
		if _, ok := pub.(*ecdsa.PublicKey); !ok {
			return fmt.Errorf("key version %d: want ecdsa, got %T", n, pub)
		}
		set.Keys = append(set.Keys, jose.JSONWebKey{Key: pub, KeyID: kid(n), Algorithm: string(jose.ES256), Use: "sig"})
	}
	k.set, k.latest, k.read = set, out.Data.LatestVersion, time.Now()
	return nil
}

func (k *transitKeys) jwks() (jose.JSONWebKeySet, error) {
	if err := k.refresh(false); err != nil {
		return jose.JSONWebKeySet{}, err
	}
	k.mu.Lock()
	defer k.mu.Unlock()
	return k.set, nil
}

func (k *transitKeys) key(id string) (*jose.JSONWebKey, error) {
	for _, force := range []bool{false, true} {
		if err := k.refresh(force); err != nil {
			return nil, err
		}
		k.mu.Lock()
		found := k.set.Key(id)
		k.mu.Unlock()
		if len(found) > 0 {
			return &found[0], nil
		}
	}
	return nil, fmt.Errorf("unknown kid %q", id)
}

// sign builds header.payload itself and asks Transit for an ES256 signature.
// marshaling_algorithm=jws makes Transit return the raw r||s form a JWS
// needs, base64url without padding, behind a "vault:vN:" prefix.
func (k *transitKeys) sign(claims any) (string, error) {
	if err := k.refresh(false); err != nil {
		return "", err
	}
	k.mu.Lock()
	version := k.latest
	k.mu.Unlock()

	header, err := json.Marshal(map[string]string{"alg": "ES256", "typ": "JWT", "kid": kid(version)})
	if err != nil {
		return "", err
	}
	payload, err := json.Marshal(claims)
	if err != nil {
		return "", err
	}
	input := base64.RawURLEncoding.EncodeToString(header) + "." + base64.RawURLEncoding.EncodeToString(payload)

	var out struct {
		Data struct {
			Signature string `json:"signature"`
		} `json:"data"`
	}
	err = k.vault.do("POST", k.mount+"/sign/"+k.name, map[string]any{
		"input":                base64.StdEncoding.EncodeToString([]byte(input)),
		"key_version":          version, // pin it: the header already names this kid
		"hash_algorithm":       "sha2-256",
		"marshaling_algorithm": "jws",
	}, &out)
	if err != nil {
		return "", err
	}
	sig, ok := strings.CutPrefix(out.Data.Signature, fmt.Sprintf("vault:v%d:", version))
	if !ok {
		return "", fmt.Errorf("unexpected signature %q", out.Data.Signature)
	}
	return input + "." + sig, nil
}
