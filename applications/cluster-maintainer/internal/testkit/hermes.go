package testkit

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strings"
	"sync"
)

// What happens to a report on its way to Hermes. Any other outcome delivers it.
const (
	Unreachable  = "unreachable"
	Refused      = "refused"       // by Telegram
	LostAnswer   = "lost answer"   // after the delivery
	GatewayError = "gateway error" // after the delivery
)

// Hermes is the webhook of Hermes 1.1.2, without a socket. It takes a report's id from
// a Standard Webhooks signature, and forgets the id of a delivery that failed
// (spike:reports-arrive-once/1).
type Hermes struct {
	Secret   string
	Outcomes []string // of the first requests

	mu        sync.Mutex
	asked     int
	ids       []string
	delivered []string
	known     map[string]bool
}

// Asked returns how many requests came.
func (h *Hermes) Asked() int {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.asked
}

// IDs returns the id of each request with a valid signature.
func (h *Hermes) IDs() []string {
	h.mu.Lock()
	defer h.mu.Unlock()
	return append([]string(nil), h.ids...)
}

// Delivered returns what the operator got.
func (h *Hermes) Delivered() []string {
	h.mu.Lock()
	defer h.mu.Unlock()
	return append([]string(nil), h.delivered...)
}

func (h *Hermes) RoundTrip(r *http.Request) (*http.Response, error) {
	h.mu.Lock()
	defer h.mu.Unlock()
	reply := func(code int, status string) (*http.Response, error) {
		return &http.Response{StatusCode: code, Header: http.Header{}, Body: io.NopCloser(strings.NewReader(`{"status":"` + status + `"}`)), Request: r}, nil
	}
	outcome := ""
	if h.asked < len(h.Outcomes) {
		outcome = h.Outcomes[h.asked]
	}
	h.asked++
	if outcome == Unreachable {
		return nil, errors.New("connection refused")
	}
	body, err := io.ReadAll(r.Body)
	if err != nil {
		return nil, err
	}
	id := r.Header.Get("webhook-id")
	sum := hmac.New(sha256.New, []byte(h.Secret))
	sum.Write([]byte(id + "." + r.Header.Get("webhook-timestamp") + "." + string(body)))
	signature := "v1," + base64.StdEncoding.EncodeToString(sum.Sum(nil))
	if r.Method != http.MethodPost || id == "" || r.Header.Get("webhook-signature") != signature {
		return reply(http.StatusNotFound, "error")
	}
	h.ids = append(h.ids, id)
	if h.known[id] {
		return reply(http.StatusOK, "duplicate")
	}
	if outcome == Refused {
		return reply(http.StatusBadGateway, "error")
	}
	var report struct{ Text string }
	if err := json.Unmarshal(body, &report); err != nil {
		return nil, err
	}
	if h.known == nil {
		h.known = map[string]bool{}
	}
	h.known[id] = true
	h.delivered = append(h.delivered, report.Text)
	switch outcome {
	case LostAnswer:
		return nil, errors.New("connection reset")
	case GatewayError:
		return reply(http.StatusGatewayTimeout, "error")
	}
	return reply(http.StatusOK, "delivered")
}
