package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"regexp"
	"strconv"
	"time"
)

const (
	traceHeader  = "x-guard-traceparent"
	traceTimeout = 5 * time.Second
	// Calls whose span is still on its way. More than this and spans are dropped.
	maxPending = 32
)

// Only a sampled trace, whose flags are odd. The gateway exports no other.
var traceparent = regexp.MustCompile(`^00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f][13579bdf]$`)

// position is where a check sits in the trace of the call it is about.
type position struct {
	trace, call, span string
}

// readPosition returns nothing when the caller's trace is missing or not kept.
func readPosition(header string) position {
	ids := traceparent.FindStringSubmatch(header)
	if ids == nil {
		return position{}
	}
	id := make([]byte, 8)
	_, _ = rand.Read(id)
	return position{trace: ids[1], call: ids[2], span: hex.EncodeToString(id)}
}

// header puts the model's own work under this check.
func (p position) header() string {
	if p.trace == "" {
		return ""
	}
	return "00-" + p.trace + "-" + p.span + "-01"
}

// Tracer adds llm-guard's result to the trace of the call it checked. The
// gateway drops the reason of an allowed call, so its own span cannot say why.
type Tracer struct {
	URL     string
	Client  *http.Client
	pending chan struct{}
}

func NewTracer(url string) *Tracer {
	return &Tracer{URL: url, Client: &http.Client{Timeout: traceTimeout}, pending: make(chan struct{}, maxPending)}
}

type attribute struct {
	Key   string `json:"key"`
	Value any    `json:"value"`
}

func text(key, value string) attribute {
	return attribute{key, map[string]string{"stringValue": value}}
}

// Send posts one span in the background. The caller never waits for it, and a
// lost span is only logged.
func (t *Tracer) Send(at position, start time.Time, res result) {
	if t == nil || at.trace == "" {
		return
	}
	body, err := json.Marshal(span(at, start, time.Now(), res))
	if err != nil {
		slog.Error("span not sent", "trace_id", at.trace, "error", err)
		return
	}
	select {
	case t.pending <- struct{}{}:
	default:
		slog.Error("span not sent", "trace_id", at.trace, "error", "too many are waiting")
		return
	}
	go func() {
		defer func() { <-t.pending }()
		if err := t.post(body); err != nil {
			slog.Error("span not sent", "trace_id", at.trace, "error", err)
		}
	}()
}

func (t *Tracer) post(body []byte) error {
	req, err := http.NewRequestWithContext(context.Background(), http.MethodPost, t.URL, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := t.Client.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return fmt.Errorf("the collector answered HTTP %d", res.StatusCode)
	}
	return nil
}

// span is one OTLP/HTTP JSON request. guard.call_span_id repeats the parent, so
// a query can put this span and the call's in one row without a join. Empty
// attributes are sent too: OpenObserve refuses a query on a column it never got.
func span(at position, start, end time.Time, res result) map[string]any {
	attributes := []attribute{
		text("guard.call_span_id", at.call),
		text("guard.phase", phaseInput),
		text("guard.verdict", res.outcome),
		text("guard.hits", res.hitList()),
		text("guard.detail", res.detail),
		text("guard.scores", res.scoreList()),
		text("guard.prompt_masked", strconv.FormatBool(res.masked)),
	}
	return map[string]any{"resourceSpans": []any{map[string]any{
		"resource": map[string]any{"attributes": []attribute{text("service.name", "llm-guard")}},
		"scopeSpans": []any{map[string]any{"spans": []any{map[string]any{
			"traceId":           at.trace,
			"spanId":            at.span,
			"parentSpanId":      at.call,
			"name":              "llm-guard " + res.outcome,
			"kind":              1,
			"startTimeUnixNano": strconv.FormatInt(start.UnixNano(), 10),
			"endTimeUnixNano":   strconv.FormatInt(end.UnixNano(), 10),
			"attributes":        attributes,
		}}}},
	}}}
}
