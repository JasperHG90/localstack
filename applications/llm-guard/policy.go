package main

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"

	"go.yaml.in/yaml/v3"
)

type Action string

const (
	Block   Action = "block"
	Flag    Action = "flag"
	Monitor Action = "monitor"
)

// Policy is one guard: a yes-or-no question about the message, and what a yes
// does. Its name is its file's name.
type Policy struct {
	Name         string  `yaml:"-"`
	Action       Action  `yaml:"action"`
	Threshold    float64 `yaml:"threshold"`
	Question     string  `yaml:"question"`
	Matches      string  `yaml:"matches"`
	DoesNotMatch string  `yaml:"does_not_match"`
}

func (p Policy) validate() error {
	switch p.Action {
	case Block, Flag, Monitor:
	default:
		return fmt.Errorf("action is %q, want block, flag or monitor", p.Action)
	}
	if !(p.Threshold > 0 && p.Threshold <= 1) {
		return fmt.Errorf("threshold is %v, want more than 0 and at most 1", p.Threshold)
	}
	if strings.TrimSpace(p.Question) == "" {
		return errors.New("question is empty")
	}
	if (p.Matches == "") != (p.DoesNotMatch == "") {
		return errors.New("matches and does_not_match go together")
	}
	return nil
}

// LoadPolicies reads every file in dir. One bad file fails them all, so a typo
// cannot quietly turn a guard off.
func LoadPolicies(dir string) ([]Policy, error) {
	files, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	if len(files) == 0 {
		return nil, fmt.Errorf("no policies in %s", dir)
	}
	var policies []Policy
	for _, file := range files {
		path := filepath.Join(dir, file.Name())
		if filepath.Ext(path) != ".yaml" {
			return nil, fmt.Errorf("%s: a policy file ends in .yaml", path)
		}
		p, err := loadPolicy(path)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", path, err)
		}
		policies = append(policies, p)
	}
	return policies, nil
}

func loadPolicy(path string) (Policy, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return Policy{}, err
	}
	p := Policy{Name: strings.TrimSuffix(filepath.Base(path), ".yaml")}
	dec := yaml.NewDecoder(bytes.NewReader(raw))
	dec.KnownFields(true)
	if err := dec.Decode(&p); err != nil && !errors.Is(err, io.EOF) {
		return Policy{}, err
	}
	if err := dec.Decode(&Policy{}); !errors.Is(err, io.EOF) {
		return Policy{}, errors.New("holds more than one policy")
	}
	return p, p.validate()
}
