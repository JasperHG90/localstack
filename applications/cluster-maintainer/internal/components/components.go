// Package components lists the upstream projects that the maintainer watches. The
// orchestrator needs their names too, to know a request for an update.
package components

import (
	_ "embed"

	"go.yaml.in/yaml/v3"
)

//go:embed components.yaml
var componentsYAML []byte

// Component is one upstream project the repository pins.
type Component struct {
	Name, Repo, Update, Why string
	Pins                    []struct{ File, Pattern string }
}

func Load() ([]Component, error) {
	var out []Component
	return out, yaml.Unmarshal(componentsYAML, &out)
}
