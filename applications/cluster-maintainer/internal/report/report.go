// Package report sends what a program has to say to the operator, through a webhook
// route of Hermes.
package report

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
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
	// Hermes delivers an id once an hour, and forgets it when the delivery failed. An
	// error may come from a proxy after Hermes delivered, so every try has the same id.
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
	fmt.Fprintf(sum, "%s.%s.%s", id, now, body)
	req.Header.Set("Content-Type", "application/json")
	// The Standard Webhooks headers. Of the signatures Hermes takes on these routes, only
	// this one covers the id, and Hermes ignores an id that is not signed.
	req.Header.Set("webhook-id", id)
	req.Header.Set("webhook-timestamp", now)
	req.Header.Set("webhook-signature", "v1,"+base64.StdEncoding.EncodeToString(sum.Sum(nil)))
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
