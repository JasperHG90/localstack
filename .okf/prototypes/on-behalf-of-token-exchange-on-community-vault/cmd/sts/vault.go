package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"strings"
)

var errNotFound = errors.New("not found")

type vaultError struct {
	status int
	errs   []string
}

func (e *vaultError) Error() string { return fmt.Sprintf("vault %d: %v", e.status, e.errs) }

// vaultClient re-reads its token on every call. Under Nomad the token is the
// one the `vault {}` block wrote to secrets/vault_token: Nomad renews it and
// replaces the file if a renewal ever fails.
type vaultClient struct {
	addr      string
	tokenFile string
}

func (v *vaultClient) token() (string, error) {
	if v.tokenFile == "" {
		return os.Getenv("VAULT_TOKEN"), nil
	}
	b, err := os.ReadFile(v.tokenFile)
	return strings.TrimSpace(string(b)), err
}

func (v *vaultClient) do(method, path string, body, out any) error {
	var buf bytes.Buffer
	if body != nil {
		if err := json.NewEncoder(&buf).Encode(body); err != nil {
			return err
		}
	}
	req, err := http.NewRequest(method, v.addr+"/v1/"+path, &buf)
	if err != nil {
		return err
	}
	tok, err := v.token()
	if err != nil {
		return err
	}
	req.Header.Set("X-Vault-Token", tok)
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode == http.StatusNotFound {
		return errNotFound
	}
	if resp.StatusCode >= 300 {
		var e struct{ Errors []string }
		_ = json.NewDecoder(resp.Body).Decode(&e)
		return &vaultError{resp.StatusCode, e.Errors}
	}
	if out == nil || resp.StatusCode == http.StatusNoContent {
		return nil
	}
	return json.NewDecoder(resp.Body).Decode(out)
}
