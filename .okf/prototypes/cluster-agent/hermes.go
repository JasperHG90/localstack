package main

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"net/http"
	"strings"
)

// Hermes is the operator's assistant, reached over A2A through agentgateway.
type Hermes struct{ API API }

// Send gives Hermes one message in a conversation of its own and returns its reply.
func (h *Hermes) Send(ctx context.Context, text string) (string, error) {
	body, err := json.Marshal(map[string]any{
		"jsonrpc": "2.0", "id": "1", "method": "SendMessage",
		"params": map[string]any{"message": map[string]any{
			"messageId": rand.Text(), "contextId": rand.Text(), "role": "ROLE_USER",
			"parts": []any{map[string]string{"text": text}},
		}},
	})
	if err != nil {
		return "", err
	}
	type parts []struct{ Text string }
	var out struct {
		Error  *struct{ Message string }
		Result struct {
			Message struct{ Parts parts }
			Task    struct {
				Status struct {
					State   string
					Message struct{ Parts parts }
				}
				Artifacts []struct{ Parts parts }
			}
		}
	}
	if err := h.API.post(ctx, "", body, http.StatusOK, &out); err != nil {
		return "", err
	}
	if out.Error != nil {
		return "", errors.New(out.Error.Message)
	}
	task := out.Result.Task
	replies := []parts{out.Result.Message.Parts}
	for _, a := range task.Artifacts {
		replies = append(replies, a.Parts)
	}
	if len(task.Artifacts) == 0 {
		replies = append(replies, task.Status.Message.Parts)
	}
	var reply strings.Builder
	for _, r := range replies {
		for _, p := range r {
			reply.WriteString(p.Text)
		}
	}
	// Hermes answers a task sent while it starts with a completed, empty one.
	if reply.Len() == 0 {
		return "", errors.New("Hermes gave no answer")
	}
	if task.Status.State == "TASK_STATE_FAILED" {
		return "", errors.New("Hermes failed: " + reply.String())
	}
	return reply.String(), nil
}
