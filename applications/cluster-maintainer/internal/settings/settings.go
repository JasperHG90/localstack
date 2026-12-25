// Package settings reads a program's environment and refuses what is not its own.
package settings

import "fmt"

// Names lists the variables of one program.
type Names struct {
	Required, Optional []string
	// Forbidden are the other program's credentials and addresses. A program that
	// finds one was started with access it must not have.
	Forbidden []string
}

// Load reads the variables and refuses to go on when a required one is missing or
// a forbidden one is set.
func Load(getenv func(string) string, names Names) (map[string]string, error) {
	for _, name := range names.Forbidden {
		if getenv(name) != "" {
			return nil, fmt.Errorf("%s is set, and this program must not have it", name)
		}
	}
	env := map[string]string{}
	for _, name := range names.Required {
		if env[name] = getenv(name); env[name] == "" {
			return nil, fmt.Errorf("%s is not set", name)
		}
	}
	for _, name := range names.Optional {
		env[name] = getenv(name)
	}
	return env, nil
}
