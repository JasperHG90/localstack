package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"regexp"
	"strings"
	"time"
)

const (
	// What the questions were measured with
	// (.okf/prototypes/content-moderation-with-a-decision-model/).
	label    = "Message a user sent to an AI assistant:\n\n"
	maxRunes = 8000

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

// lastMessage decodes a list of messages and holds only its last one.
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
		*l = lastMessage(m)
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
func (last lastMessage) userText() string {
	if last.Role != "user" {
		return ""
	}
	text := strings.TrimSpace(systemReminder.ReplaceAllString(last.Content, ""))
	if runes := []rune(text); len(runes) > maxRunes {
		text = string(runes[:maxRunes])
	}
	return text
}

// decide returns the rejection when a block policy is hit, and every hit as
// name=score, grouped by what its policy does.
func decide(policies []Policy, scores map[string]float64) (verdict, map[Action][]string) {
	hits := map[Action][]string{}
	var blocked []string
	for _, p := range policies {
		if scores[p.Name] < p.Threshold {
			continue
		}
		hits[p.Action] = append(hits[p.Action], fmt.Sprintf("%s=%.2f", p.Name, scores[p.Name]))
		if p.Action == Block {
			blocked = append(blocked, p.Name)
		}
	}
	if len(blocked) == 0 {
		return verdict{Reason: "no block policy was hit"}, hits
	}
	return verdict{
		Body:       "Blocked by the LLM guard: " + strings.Join(blocked, ", "),
		StatusCode: http.StatusForbidden,
		Reason:     strings.Join(hits[Block], ", "),
	}, hits
}

func (g *Guard) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /request", g.checkPrompt)
	return mux
}

// checkPrompt answers 200 with a verdict. Any other status makes the gateway
// apply its failureMode. The log holds scores and never the text.
func (g *Guard) checkPrompt(w http.ResponseWriter, r *http.Request) {
	caller := r.Header.Get("x-guard-caller")
	if g.SkipCallers[caller] {
		skip(w, caller, "caller is not checked")
		return
	}
	var prompt promptRequest
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&prompt); err != nil {
		slog.Error("unreadable webhook call", "caller", caller, "error", err)
		http.Error(w, "unreadable webhook call", http.StatusBadRequest)
		return
	}
	text := prompt.Body.Messages.userText()
	if text == "" {
		skip(w, caller, "the last message is not a user's")
		return
	}
	if o, ok := g.recent.get(text); ok {
		if o.failed {
			http.Error(w, "the decision model did not answer", http.StatusBadGateway)
			return
		}
		answer(w, o.verdict)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), g.Timeout)
	defer cancel()
	start := time.Now()
	scores, err := g.Judge.Scores(ctx, g.Policies, label+text)
	ms := time.Since(start).Milliseconds()
	if err != nil {
		// A caller that hung up says nothing about the model.
		if r.Context().Err() == nil {
			g.recent.put(text, verdict{}, true)
		}
		slog.Error("not checked", "caller", caller, "ms", ms, "error", err)
		http.Error(w, "the decision model did not answer", http.StatusBadGateway)
		return
	}
	v, hits := decide(g.Policies, scores)
	g.recent.put(text, v, false)
	slog.Info("checked", "caller", caller, "ms", ms,
		"block", hits[Block], "flag", hits[Flag], "monitor", hits[Monitor], "scores", scores)
	answer(w, v)
}

// skip lets a call through unscored. The gateway shows it as allowed, so the log
// line is the one record that nothing was checked.
func skip(w http.ResponseWriter, caller, reason string) {
	slog.Info("skipped", "caller", caller, "reason", reason)
	answer(w, verdict{Reason: reason})
}

func answer(w http.ResponseWriter, v verdict) {
	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(map[string]verdict{"action": v}); err != nil {
		slog.Error("the gateway hung up", "error", err)
	}
}
