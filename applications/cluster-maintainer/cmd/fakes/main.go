// fakes plays the rest of the world when the agents run on a laptop:
//
//	fakes serve                    is OpenObserve, GitHub and the model
//	fakes ask URL CALLERS TEXT     asks an agent a question and prints its answer
package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"strings"
	"time"
)

func main() {
	log.SetFlags(0)
	var err error
	switch args := os.Args[1:]; {
	case len(args) == 1 && args[0] == "serve":
		err = http.ListenAndServe(":8000", world())
	case len(args) == 4 && args[0] == "ask":
		err = ask(args[1], args[2], args[3])
	default:
		err = errors.New("use `fakes serve` or `fakes ask URL CALLERS TEXT`")
	}
	if err != nil {
		log.Fatal(err)
	}
}

func world() http.Handler {
	mux := http.NewServeMux()
	openObserve(mux)
	github(mux)
	model(mux)
	return mux
}

func answer(w http.ResponseWriter, body any) {
	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(body); err != nil {
		log.Print(err)
	}
}

// ask sends text as the first caller in the file callers, which holds name:token lines.
func ask(url, callers, text string) error {
	file, err := os.Open(callers)
	if err != nil {
		return err
	}
	defer file.Close()
	lines := bufio.NewScanner(file)
	lines.Scan()
	_, token, _ := strings.Cut(strings.TrimSpace(lines.Text()), ":")
	body, err := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": map[string]any{
		"message": map[string]any{"messageId": "m", "role": "ROLE_USER", "parts": []any{map[string]string{"text": text}}},
	}})
	if err != nil {
		return err
	}
	resp, err := send(url, token, string(body))
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	var out struct {
		Error  json.RawMessage
		Result struct {
			Task struct {
				Status    struct{ State string }
				Artifacts []struct{ Parts []struct{ Text string } }
			}
		}
	}
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		return fmt.Errorf("HTTP %d: %w", resp.StatusCode, err)
	}
	if state := out.Result.Task.Status.State; state != "TASK_STATE_COMPLETED" {
		return fmt.Errorf("HTTP %d, state %q, error %s. The agent's log says more", resp.StatusCode, state, out.Error)
	}
	for _, artifact := range out.Result.Task.Artifacts {
		for _, part := range artifact.Parts {
			fmt.Println(part.Text)
		}
	}
	return nil
}

// send waits for the agent to start listening.
func send(url, token, body string) (*http.Response, error) {
	for deadline := time.Now().Add(20 * time.Second); ; time.Sleep(200 * time.Millisecond) {
		req, err := http.NewRequest(http.MethodPost, url, strings.NewReader(body))
		if err != nil {
			return nil, err
		}
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("A2A-Version", "1.0")
		req.Header.Set("Authorization", "Bearer "+token)
		resp, err := http.DefaultClient.Do(req)
		if err == nil || time.Now().After(deadline) {
			return resp, err
		}
	}
}
