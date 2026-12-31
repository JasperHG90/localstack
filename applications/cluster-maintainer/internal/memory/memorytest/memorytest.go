// Package memorytest stands in for Grafeo where its library is missing.
package memorytest

import (
	"encoding/json"
	"path/filepath"
	"strings"
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
)

// Graph holds facts and conversations. It knows every entity, unless Unseen is set.
type Graph struct {
	Facts    []memory.Fact
	Sessions map[string]string
	Unseen   bool
}

// New returns an empty graph, and a memory in it that writes its export to a folder of t.
func New(t *testing.T, facts ...memory.Fact) (*Graph, *memory.Memory) {
	g := &Graph{Facts: facts, Sessions: map[string]string{}}
	return g, memory.New(g, filepath.Join(t.TempDir(), "facts.json"))
}

func (g *Graph) Write(params map[string]any, statements ...string) error {
	if strings.Contains(strings.Join(statements, " "), "CREATE (:Fact") {
		g.Facts = append(g.Facts, memory.Fact{
			ID: params["id"].(string), Text: params["text"].(string), Evidence: params["evidence"].(string),
			Copied: params["copied"].(bool), Fix: params["fix"].(string), About: params["about"].([]string),
		})
	}
	if messages, ok := params["messages"].(string); ok {
		g.Sessions[params["key"].(string)] = messages
	}
	return nil
}

func (g *Graph) Read(query string, params map[string]any, out any) error {
	var rows any = []any{}
	switch {
	case strings.Contains(query, "f.evidence AS evidence"):
		rows = g.Facts
	case strings.Contains(query, "(e:Entity {key: $key})"):
		if g.Unseen {
			break
		}
		rows = []any{map[string]any{"key": params["key"]}}
	case strings.Contains(query, "(s:Session {key: $key})"):
		if messages, ok := g.Sessions[params["key"].(string)]; ok {
			rows = []any{map[string]string{"messages": messages}}
		}
	}
	body, err := json.Marshal(rows)
	if err != nil {
		return err
	}
	return json.Unmarshal(body, out)
}

func (*Graph) Close() error { return nil }
