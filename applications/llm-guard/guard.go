package main

import (
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"maps"
	"net/http"
	"regexp"
	"slices"
	"strings"
	"time"
)

const (
	// What the questions were measured with
	// (.okf/prototypes/content-moderation-with-a-decision-model/).
	label    = "Message a user sent to an AI assistant:\n\n"
	maxRunes = 8000

	// What the gateway puts in place of a secret, before it calls llm-guard.
	mask = "<masked>"

	// What the jobspec's memory holds. The gateway itself takes 32 MiB.
	maxBody = 8 << 20
)

// Claude Code adds these to a user's message. The user did not write them.
var systemReminder = regexp.MustCompile(`(?s)<system-reminder>.*?</system-reminder>`)

type Guard struct {
	Policies []Policy
	Judge    Judge
	Timeout  time.Duration
	// SkipCallers are gateway callers whose prompts quote text already checked.
	SkipCallers map[string]bool
	Tracer      *Tracer
	recent      Recent
}

// The webhook's wire format: crates/agentgateway/src/llm/policy/webhook.rs in
// agentgateway v1.8.1. The gateway sends the whole conversation.
type message struct {
	Role    string `json:"role"`
	Content string `json:"content"`
}

type promptRequest struct {
	Body struct {
		Messages lastMessage `json:"messages"`
	} `json:"body"`
}

// lastMessage decodes a list of messages and holds only its last one, not
// counting system messages: Claude Code puts what a prompt hook returned in one
// after the user's message.
type lastMessage message

func (l *lastMessage) UnmarshalJSON(raw []byte) error {
	dec := json.NewDecoder(bytes.NewReader(raw))
	if _, err := dec.Token(); err != nil {
		return err
	}
	for dec.More() {
		var m message
		if err := dec.Decode(&m); err != nil {
			return err
		}
		if m.Role != "system" && m.Role != "developer" {
			*l = lastMessage(m)
		}
	}
	return nil
}

type verdict struct {
	Body       string `json:"body,omitempty"`
	StatusCode int    `json:"status_code,omitempty"`
	Reason     string `json:"reason"`
}

// userText is the message without the reminders, cut to what the questions were
// measured at. It is empty when a user did not write it.
func (last lastMessage) userText() (text string, masked bool) {
	if last.Role != "user" {
		return "", false
	}
	text = strings.TrimSpace(systemReminder.ReplaceAllString(last.Content, ""))
	masked = strings.Contains(text, mask)
	if runes := []rune(text); len(runes) > maxRunes {
		text = string(runes[:maxRunes])
	}
	return text, masked
}

// decide rejects when a block policy is hit. Every hit is kept as name=score,
// grouped by what its policy does.
func decide(policies []Policy, scores map[string]float64) result {
	res := result{outcome: outcomePass, hits: map[Action][]string{}, scores: scores}
	var blocked []string
	for _, p := range policies {
		if scores[p.Name] < p.Threshold {
			continue
		}
		res.hits[p.Action] = append(res.hits[p.Action], fmt.Sprintf("%s=%.2f", p.Name, scores[p.Name]))
		if p.Action == Block {
			blocked = append(blocked, p.Name)
		}
	}
	if len(blocked) == 0 {
		if len(res.hits[Flag]) > 0 {
			res.outcome = outcomeFlag
		}
		res.verdict = verdict{Reason: "no block policy was hit"}
		return res
	}
	res.outcome = outcomeBlock
	res.verdict = verdict{
		Body:       "Blocked by the LLM guard: " + strings.Join(blocked, ", "),
		StatusCode: http.StatusForbidden,
		Reason:     strings.Join(res.hits[Block], ", "),
	}
	return res
}

func (g *Guard) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /request", g.checkPrompt)
	return mux
}

// phaseInput says a log line or span is about a prompt, the model's input.
const phaseInput = "input"

// What happened to a prompt. The first three are verdicts on its scores.
const (
	outcomePass   = "pass"
	outcomeFlag   = "flag"
	outcomeBlock  = "block"
	outcomeSkip   = "skip"
	outcomeFailed = "failed"
)

type result struct {
	// masked says the gateway replaced a secret in this very message.
	masked  bool
	outcome string
	detail  string
	verdict verdict
	hits    map[Action][]string
	scores  map[string]float64
}

// hitList names every hit with its action, as "hate=0.90 (block)".
func (r result) hitList() string {
	var all []string
	for _, action := range []Action{Block, Flag, Monitor} {
		for _, hit := range r.hits[action] {
			all = append(all, fmt.Sprintf("%s (%s)", hit, action))
		}
	}
	return strings.Join(all, ", ")
}

// scoreList names every score, highest first, as "hate=0.90, secrets=0.12".
func (r result) scoreList() string {
	names := slices.SortedFunc(maps.Keys(r.scores), func(a, b string) int {
		return cmp.Or(cmp.Compare(r.scores[b], r.scores[a]), cmp.Compare(a, b))
	})
	for i, name := range names {
		names[i] = fmt.Sprintf("%s=%.2f", name, r.scores[name])
	}
	return strings.Join(names, ", ")
}

func failed(detail string) result { return result{outcome: outcomeFailed, detail: detail} }

// checkPrompt answers 200 with a verdict. Any other status makes the gateway
// apply its failureMode. The log and the span hold scores and never the text.
func (g *Guard) checkPrompt(w http.ResponseWriter, r *http.Request) {
	start := time.Now()
	caller := r.Header.Get("x-guard-caller")
	at := readPosition(r.Header.Get(traceHeader))
	// Only prompts reach the guard: the gateway checks no reply.
	log := slog.With("phase", phaseInput, "caller", caller)
	if at.trace != "" {
		log = log.With("trace_id", at.trace, "span_id", at.span)
	}
	res, status := g.check(w, r, caller, at, log)
	g.Tracer.Send(at, start, res)
	if res.outcome == outcomeFailed {
		http.Error(w, res.detail, status)
		return
	}
	answer(w, res.verdict)
}

func (g *Guard) check(w http.ResponseWriter, r *http.Request, caller string, at position, log *slog.Logger) (result, int) {
	if g.SkipCallers[caller] {
		return skip(log, "caller is not checked"), http.StatusOK
	}
	var prompt promptRequest
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&prompt); err != nil {
		log.Error("unreadable webhook call", "error", err)
		return failed("unreadable webhook call"), http.StatusBadRequest
	}
	text, masked := prompt.Body.Messages.userText()
	if text == "" {
		return skip(log, "the last message is not a user's"), http.StatusOK
	}
	if res, ok := g.recent.get(text); ok {
		res.masked = masked
		if res.outcome == outcomeFailed {
			log.Error("not checked", "reused", true, "error", res.detail)
		} else {
			logChecked(log.With("reused", true), res)
		}
		return res, http.StatusBadGateway
	}
	ctx, cancel := context.WithTimeout(r.Context(), g.Timeout)
	defer cancel()
	start := time.Now()
	scores, err := g.Judge.Scores(ctx, g.Policies, label+text, at.header())
	ms := time.Since(start).Milliseconds()
	if err != nil {
		res := failed("the decision model did not answer")
		res.masked = masked
		// A caller that hung up says nothing about the model.
		if r.Context().Err() == nil {
			g.recent.put(text, res)
		}
		log.Error("not checked", "ms", ms, "error", err)
		return res, http.StatusBadGateway
	}
	res := decide(g.Policies, scores)
	res.masked = masked
	g.recent.put(text, res)
	logChecked(log.With("ms", ms), res)
	return res, http.StatusOK
}

func logChecked(log *slog.Logger, res result) {
	log.Info("checked", "verdict", res.outcome,
		"block", res.hits[Block], "flag", res.hits[Flag], "monitor", res.hits[Monitor], "scores", res.scores)
}

// skip lets a call through unscored. The gateway shows it as allowed, so the log
// line and the span are what say that nothing was checked.
func skip(log *slog.Logger, reason string) result {
	log.Info("skipped", "reason", reason)
	return result{outcome: outcomeSkip, detail: reason, verdict: verdict{Reason: reason}}
}

func answer(w http.ResponseWriter, v verdict) {
	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(map[string]verdict{"action": v}); err != nil {
		slog.Error("the gateway hung up", "error", err)
	}
}
