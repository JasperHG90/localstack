package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
)

// Judge asks one decision model every policy's question about a text, in one
// call. The model answers each question on its own.
type Judge struct {
	URL    string
	Model  string
	Client *http.Client
}

// The System One format. The gateway also takes the OpenAI Decisions format, but
// v1.8.1 drops a yes-or-no question's criteria when it converts one.
type question struct {
	Type         string    `json:"type"`
	Instructions string    `json:"instructions"`
	Criteria     *criteria `json:"criteria,omitempty"`
}

type criteria struct {
	True  string `json:"true"`
	False string `json:"false"`
}

type modelRequest struct {
	Model     string              `json:"model"`
	State     string              `json:"state"`
	Questions map[string]question `json:"questions"`
}

type modelResponse struct {
	Answers map[string]struct {
		Probability *float64 `json:"noul"`
	} `json:"answers"`
}

// Scores returns the probability of a yes for each policy, by name. A policy
// the model left unanswered is an error: a missing score is not a pass.
func (j Judge) Scores(ctx context.Context, policies []Policy, text, parent string) (map[string]float64, error) {
	ask := modelRequest{Model: j.Model, State: text, Questions: map[string]question{}}
	for _, p := range policies {
		q := question{Type: "noul", Instructions: p.Question}
		if p.Matches != "" {
			q.Criteria = &criteria{True: p.Matches, False: p.DoesNotMatch}
		}
		ask.Questions[p.Name] = q
	}
	body, err := json.Marshal(ask)
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, j.URL, bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	if parent != "" {
		req.Header.Set("traceparent", parent)
	}
	res, err := j.Client.Do(req)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		// The body can quote the message, so it stays out of the error.
		return nil, fmt.Errorf("the model answered HTTP %d", res.StatusCode)
	}
	var answer modelResponse
	if err := json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(&answer); err != nil {
		return nil, fmt.Errorf("the model's answer: %w", err)
	}
	scores := make(map[string]float64, len(policies))
	for _, p := range policies {
		score := answer.Answers[p.Name].Probability
		if score == nil {
			return nil, fmt.Errorf("the model gave no score for %s", p.Name)
		}
		scores[p.Name] = *score
	}
	return scores, nil
}
