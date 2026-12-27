package api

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

// New returns the API at url.
func New(url string, client *http.Client) API { return API{URL: url, Client: client} }

func (a API) Get(ctx context.Context, path string, query url.Values) ([]byte, error) {
	target := strings.TrimSuffix(a.URL, "/") + path
	if len(query) > 0 {
		target += "?" + query.Encode()
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, target, nil)
	if err != nil {
		return nil, err
	}
	return a.Do(req, http.StatusOK)
}

func (a API) Post(ctx context.Context, path string, body []byte, want int, out any) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimSuffix(a.URL, "/")+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	answer, err := a.Do(req, want)
	if err != nil || out == nil {
		return err
	}
	return json.Unmarshal(answer, out)
}

func (a API) Do(req *http.Request, want int) ([]byte, error) {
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
		return nil, fmt.Errorf("HTTP %d: %s", resp.StatusCode, Clip(string(body), 300))
	}
	if len(body) > maxBody {
		return nil, errors.New("the answer is too large, ask for something narrower")
	}
	return body, nil
}

func (a API) GetJSON(ctx context.Context, path string, query url.Values, out any) error {
	body, err := a.Get(ctx, path, query)
	if err != nil {
		return err
	}
	return json.Unmarshal(body, out)
}

// TokenClient sends the token in file with every request. It reads the file each
// time, because the tokens are short-lived and rewritten in place. It follows no
// redirect, which would take the token to another host. With the prefix "Basic " the
// file holds user:password.
func TokenClient(header, prefix, file string, timeout time.Duration) *http.Client {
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

type sessionKey struct{}

// WithSession names the conversation that the calls to agentgateway belong to.
func WithSession(ctx context.Context, session string) context.Context {
	return context.WithValue(ctx, sessionKey{}, session)
}

// GatewayClient is a TokenClient for agentgateway, which also gets the session. It
// groups the calls in OpenObserve by it. No other service is told.
func GatewayClient(file string, timeout time.Duration) *http.Client {
	client := TokenClient("Authorization", "Bearer ", file, timeout)
	send := client.Transport
	client.Transport = roundTripper(func(req *http.Request) (*http.Response, error) {
		if session, ok := req.Context().Value(sessionKey{}).(string); ok {
			req = req.Clone(req.Context())
			req.Header.Set("x-session-id", session)
		}
		return send.RoundTrip(req)
	})
	return client
}

type roundTripper func(*http.Request) (*http.Response, error)

func (f roundTripper) RoundTrip(req *http.Request) (*http.Response, error) { return f(req) }

// Clip shortens s to max bytes and says so.
func Clip(s string, max int) string {
	if len(s) <= max {
		return s
	}
	return strings.ToValidUTF8(s[:max], "") + " [cut]"
}
