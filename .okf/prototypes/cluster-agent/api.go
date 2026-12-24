package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
)

// maxBody leaves room for the repository's archive, the largest thing read.
const maxBody = 64 << 20

// API is one HTTP API.
type API struct {
	URL    string
	Client *http.Client
}

func (a API) get(ctx context.Context, path string, query url.Values) ([]byte, error) {
	target := strings.TrimSuffix(a.URL, "/") + path
	if len(query) > 0 {
		target += "?" + query.Encode()
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, target, nil)
	if err != nil {
		return nil, err
	}
	return a.do(req, http.StatusOK)
}

func (a API) post(ctx context.Context, path string, body []byte, want int, out any) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimSuffix(a.URL, "/")+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("A2A-Version", "1.0")
	answer, err := a.do(req, want)
	if err != nil || out == nil {
		return err
	}
	return json.Unmarshal(answer, out)
}

func (a API) do(req *http.Request, want int) ([]byte, error) {
	resp, err := a.Client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	body, err := io.ReadAll(io.LimitReader(resp.Body, maxBody+1))
	if err != nil {
		return nil, err
	}
	if resp.StatusCode != want {
		return nil, fmt.Errorf("HTTP %d: %s", resp.StatusCode, clip(string(body), 300))
	}
	if len(body) > maxBody {
		return nil, errors.New("the answer is too large, ask for something narrower")
	}
	return body, nil
}

func (a API) getJSON(ctx context.Context, path string, query url.Values, out any) error {
	body, err := a.get(ctx, path, query)
	if err != nil {
		return err
	}
	return json.Unmarshal(body, out)
}

// tokenClient sends the token in file with every request. It reads the file each
// time, because the tokens are short-lived and rewritten in place. It follows no
// redirect, which would take the token to another host. With the prefix "Basic " the
// file holds user:password.
func tokenClient(header, prefix, file string, timeout time.Duration) *http.Client {
	return &http.Client{
		Timeout:       timeout,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		Transport: roundTripper(func(req *http.Request) (*http.Response, error) {
			if header != "" {
				token, err := os.ReadFile(file)
				if err != nil {
					return nil, err
				}
				value := strings.TrimSpace(string(token))
				if prefix == "Basic " {
					value = base64.StdEncoding.EncodeToString([]byte(value))
				}
				req = req.Clone(req.Context())
				req.Header.Set(header, prefix+value)
			}
			return http.DefaultTransport.RoundTrip(req)
		}),
	}
}

type roundTripper func(*http.Request) (*http.Response, error)

func (f roundTripper) RoundTrip(req *http.Request) (*http.Response, error) { return f(req) }

func clip(s string, max int) string {
	if len(s) <= max {
		return s
	}
	return strings.ToValidUTF8(s[:max], "") + " [cut]"
}
