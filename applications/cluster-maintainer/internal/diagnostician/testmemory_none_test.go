//go:build !grafeo

package diagnostician

import (
	"encoding/json"
	"testing"
)

// sessionsOnly stands in for Grafeo where its library is missing. It keeps conversations and nothing else.
type sessionsOnly map[string]string

func (g sessionsOnly) write(params map[string]any, _ ...string) error {
	g[params["key"].(string)] = params["messages"].(string)
	return nil
}

func (g sessionsOnly) read(_ string, params map[string]any, out any) error {
	if body, ok := g[params["key"].(string)]; ok {
		row, _ := json.Marshal([]map[string]string{{"messages": body}})
		return json.Unmarshal(row, out)
	}
	return nil
}

func (sessionsOnly) close() error { return nil }

func testMemory(*testing.T) *Memory { return &Memory{graph: sessionsOnly{}} }
