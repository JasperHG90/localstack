// Package report sends what a program has to say to the operator, through a webhook
// route of Hermes.
package report

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"os"
	"strconv"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

const (
	retryEvery = time.Minute
	// GiveUpAfter is how long Send tries.
	GiveUpAfter = time.Hour
)

// Sender signs reports with the secret in SecretFile. Hermes checks the signature,
// and runs no model on the text.
type Sender struct {
	URL, SecretFile string
	Client          *http.Client
}

// New returns a sender to the route at url.
func New(url, secretFile string) *Sender {
	return &Sender{
		URL: url, SecretFile: secretFile,
		// Hermes may take minutes over a Telegram that fails. Giving up on it earlier would
		// turn that failure into a "duplicate".
		Client: api.TokenClient("", "", "", 280*time.Second),
	}
}

// Send reports whether text was delivered. It gives up after an hour.
func (s *Sender) Send(ctx context.Context, text string) bool {
	// Hermes remembers an id for an hour, also when the delivery failed, and answers a
	// repeat with 200. So a refused report needs a new id. One without an answer may
	// have arrived, and keeps its id.
	id := rand.Text()
	for first := time.Now(); time.Since(first) < GiveUpAfter; time.Sleep(retryEvery) {
		status, answer, err := s.post(ctx, id, text)
		if err != nil {
			slog.Warn("report not answered", "error", err)
			continue
		}
		if status == http.StatusOK {
			slog.Info("report delivered", "status", answer)
			return true
		}
		slog.Warn("report refused", "code", status)
		id = rand.Text()
	}
	slog.Error("report given up")
	return false
}

// post returns the code, and Hermes's word for what it did, such as "duplicate".
func (s *Sender) post(ctx context.Context, id, text string) (int, string, error) {
	secret, err := os.ReadFile(s.SecretFile)
	if err != nil {
		return 0, "", err
	}
	body, err := json.Marshal(map[string]string{"text": text})
	if err != nil {
		return 0, "", err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, s.URL, bytes.NewReader(body))
	if err != nil {
		return 0, "", err
	}
	now := strconv.FormatInt(time.Now().Unix(), 10)
	sum := hmac.New(sha256.New, bytes.TrimSpace(secret))
	fmt.Fprintf(sum, "%s.%s", now, body)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("webhook-id", id)
	req.Header.Set("X-Webhook-Timestamp", now)
	req.Header.Set("X-Webhook-Signature-V2", hex.EncodeToString(sum.Sum(nil)))
	resp, err := s.Client.Do(req)
	if err != nil {
		return 0, "", err
	}
	defer resp.Body.Close()
	var answer struct{ Status string }
	// Only the log needs the body.
	_ = json.NewDecoder(io.LimitReader(resp.Body, 1<<16)).Decode(&answer)
	return resp.StatusCode, answer.Status, nil
}
