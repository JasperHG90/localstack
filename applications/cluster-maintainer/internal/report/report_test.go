package report

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"io"
	"net/http"
	"strconv"
	"testing"
	"testing/synctest"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/testkit"
)

type transport func(*http.Request) (*http.Response, error)

func (f transport) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestEveryTryIsSignedOverItsIDTimestampAndBody(t *testing.T) {
	type try struct{ id, stamp string }
	var tries []try
	s := New("http://hermes.test/webhooks/x", testkit.TokenFile(t, "a-secret\n"))
	synctest.Test(t, func(t *testing.T) {
		s.Client = &http.Client{Transport: transport(func(r *http.Request) (*http.Response, error) {
			body, err := io.ReadAll(r.Body)
			if err != nil {
				return nil, err
			}
			got := try{r.Header.Get("webhook-id"), r.Header.Get("webhook-timestamp")}
			tries = append(tries, got)
			if want := strconv.FormatInt(time.Now().Unix(), 10); got.stamp != want {
				t.Errorf("timestamp %q, not %q", got.stamp, want)
			}
			sum := hmac.New(sha256.New, []byte("a-secret"))
			sum.Write([]byte(got.id + "." + got.stamp + "." + string(body)))
			if want := "v1," + base64.StdEncoding.EncodeToString(sum.Sum(nil)); r.Header.Get("webhook-signature") != want {
				t.Errorf("signature %q, not %q", r.Header.Get("webhook-signature"), want)
			}
			code := http.StatusOK
			if len(tries) == 1 {
				code = http.StatusBadGateway
			}
			return &http.Response{StatusCode: code, Header: http.Header{}, Body: http.NoBody}, nil
		})}
		if !s.Send(t.Context(), "a text") {
			t.Error("not delivered")
		}
	})
	if len(tries) != 2 || tries[0].id == "" || tries[0].id != tries[1].id || tries[0].stamp >= tries[1].stamp {
		t.Errorf("the tries %q", tries)
	}
}
