// Package testkit holds the fakes that the tests of both agents share.
package testkit

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/agent"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

// Callers names both callers the tests use, with the tokens RPC sends.
const Callers = "hermes:hermes-token-0123456789\noperator:operator-token-0123456789"

// TokenFile writes a token to a file of its own.
func TokenFile(t *testing.T, token string) string {
	path := filepath.Join(t.TempDir(), "token")
	if err := os.WriteFile(path, []byte(token+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

// Text returns a tool's answer as the model gets it.
func Text(t *testing.T, out any, err error) string {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
	if s, ok := out.(string); ok {
		return s
	}
	body, _ := json.Marshal(out)
	return string(body)
}

// FakeModel plays back replies and keeps the requests it got.
type FakeModel struct {
	*httptest.Server
	mu       sync.Mutex
	Requests []string
	Sessions []string // the x-session-id of each request
}

// NewFakeModel serves reply as an OpenAI-compatible model.
func NewFakeModel(t *testing.T, reply func(request string) string) *FakeModel {
	m := &FakeModel{}
	m.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		m.mu.Lock()
		m.Requests = append(m.Requests, string(body))
		m.Sessions = append(m.Sessions, r.Header.Get("x-session-id"))
		m.mu.Unlock()
		if r.Header.Get("Authorization") != "Bearer model-token" {
			http.Error(w, "no", http.StatusUnauthorized)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprintf(w, `{"id":"x","object":"chat.completion","model":"m","choices":[{"index":0,"message":%s,"finish_reason":"stop"}]}`, reply(string(body)))
	}))
	t.Cleanup(m.Close)
	return m
}

func (m *FakeModel) Config(t *testing.T) agent.ModelConfig {
	return agent.ModelConfig{URL: m.URL + "/v1", Name: "m", Client: api.GatewayClient(TokenFile(t, "model-token"), time.Second)}
}

// CallTool is a model reply that calls a tool.
func CallTool(name, args string) string {
	quoted, _ := json.Marshal(args)
	return fmt.Sprintf(`{"role":"assistant","content":"","tool_calls":[{"id":"c1","type":"function","function":{"name":"%s","arguments":%s}}]}`, name, quoted)
}

// RPC sends one A2A call as caller, whose token is NAME-token-0123456789.
func RPC(t *testing.T, srv *httptest.Server, caller, method, params string) (int, string) {
	t.Helper()
	req, _ := http.NewRequest("POST", srv.URL+"/", strings.NewReader(fmt.Sprintf(`{"jsonrpc":"2.0","id":1,"method":"%s","params":%s}`, method, params)))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("A2A-Version", "1.0")
	req.Header.Set("Authorization", "Bearer "+caller+"-token-0123456789")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(body)
}

// Question holds the parameters of SendMessage.
func Question(text string) string {
	return fmt.Sprintf(`{"message":{"messageId":"m","role":"ROLE_USER","contextId":"shared","parts":[{"text":"%s"}]}}`, text)
}
