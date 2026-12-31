//go:build grafeo

package memory

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func openTest(t *testing.T, dir string) *Memory {
	t.Helper()
	m, err := Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { m.Close() })
	m.Terms = Terms{Kinds: []string{"job", "node"}, Source: "log"}
	m.Embed = byTopic
	m.Known = func(_ context.Context, kind, name string) error {
		if name == "typo" {
			return errors.New(kind + ":typo may not exist")
		}
		return nil
	}
	return m
}

// byTopic is a stand-in for the embedding model: texts on one topic point one way.
func byTopic(_ context.Context, texts []string) ([][]float32, error) {
	var out [][]float32
	for _, text := range texts {
		v := []float32{0.01, 0.01, 0.01, 0.01}
		for i, topic := range [][]string{{"memory", "oom", "ram"}, {"disk", "full"}, {"certificate", "tls"}} {
			for _, w := range topic {
				if strings.Contains(strings.ToLower(text), w) {
					v[i] = 1
				}
			}
		}
		out = append(out, v)
	}
	return out, nil
}

func TestRememberAndRecall(t *testing.T) {
	dir := t.TempDir()
	m := openTest(t, dir)
	task := func() context.Context {
		ctx, _ := Begin(context.Background(), "hermes/1")
		return ctx
	}
	save := func(in Note) string {
		t.Helper()
		if in.Evidence == "" {
			in.Evidence = "a log line at 10:00"
		}
		out, err := m.Remember(task(), in)
		if err != nil {
			t.Fatal(err)
		}
		return strings.TrimPrefix(out.(string), "saved as ")
	}
	refuse := func(why string, in Note) {
		t.Helper()
		if _, err := m.Remember(task(), in); err == nil || !strings.Contains(err.Error(), why) {
			t.Errorf("want a refusal with %q, got %v", why, err)
		}
	}
	find := func(query, about string) []Fact {
		t.Helper()
		out, err := m.Recall(context.Background(), Query{Query: query, About: about})
		if err != nil {
			t.Fatal(err)
		}
		facts, _ := out.([]Fact)
		return facts
	}
	if got := find("anything", ""); len(got) != 0 {
		t.Fatalf("an empty memory answered %v", got)
	}

	first := save(Note{Text: "openviking restarts because it is OOM killed at 512 MB", About: []string{"job:openviking", "node:radxa"}, Fix: "it's a \"bigger\" limit"})
	save(Note{Text: "registry fails when the disk is full", About: []string{"job:registry"}})
	if got := find("which service lacks RAM", ""); len(got) == 0 || got[0].ID != first || len(got[0].About) != 2 || got[0].Fix != "it's a \"bigger\" limit" {
		t.Errorf("not found by meaning: %+v", got)
	}
	if got := find("anything", "job:registry"); len(got) != 1 || !strings.Contains(got[0].Text, "disk") {
		t.Errorf("not found by job: %+v", got)
	}

	refuse("already says nearly this", Note{Text: "openviking runs out of memory", Evidence: "x", About: []string{"job:openviking"}})
	refuse("may not exist", Note{Text: "a", Evidence: "x", About: []string{"job:typo"}})
	refuse("must be job:", Note{Text: "a", Evidence: "x", About: []string{"openviking"}})
	refuse("secret", Note{Text: "a", Evidence: "token ghp_" + strings.Repeat("a", 36), About: []string{"job:web"}})
	refuse("still stands", Note{Text: "a", Evidence: "x", About: []string{"job:web"}, Replaces: "nope"})

	second := save(Note{Text: "openviking restarts on a failing health check, not on memory", About: []string{"job:openviking"}, Replaces: first})
	if got := find("openviking memory", "job:openviking"); len(got) != 1 || got[0].ID != second || len(got[0].Replaced) != 1 {
		t.Errorf("the corrected fact still stands: %+v", got)
	}
	refuse("still stands", Note{Text: "a", Evidence: "x", About: []string{"job:web"}, Replaces: first})

	// Without the embedding model it finds words, and gives the vector later.
	m.Embed = func(context.Context, []string) ([][]float32, error) { return nil, errors.New("the Jetson is away") }
	save(Note{Text: "haproxy logs PR_END_OF_FILE for an expired certificate", About: []string{"job:haproxy"}})
	if got := find("what is PR_END_OF_FILE", ""); len(got) != 1 {
		t.Errorf("not found by word: %+v", got)
	}
	m.Embed = byTopic
	if got := find("TLS trouble", ""); len(got) == 0 || !strings.Contains(got[0].Text, "haproxy") {
		t.Errorf("no vector was given later: %+v", got)
	}

	full, spent := Begin(context.Background(), "hermes/1")
	spent.saved = maxRemembered
	if _, err := m.Remember(full, Note{Text: "one more", Evidence: "x", About: []string{"job:web"}}); err == nil {
		t.Error("a task saved without limit")
	}
	export, err := os.ReadFile(filepath.Join(dir, "facts.json"))
	if err != nil || !strings.Contains(string(export), first) || !strings.Contains(string(export), `"closed"`) {
		t.Errorf("export: %v %s", err, export)
	}

	m.Close()
	m = openTest(t, dir)
	if got := find("openviking", "job:openviking"); len(got) != 1 || got[0].ID != second {
		t.Errorf("lost after a restart: %+v", got)
	}
}

func TestACorrectedFactIsSavedAtTheSecondTry(t *testing.T) {
	dir := t.TempDir()
	m := openTest(t, dir)
	ctx, task := Begin(context.Background(), "hermes/1")
	in := Note{Text: "the disk is full " + strings.Repeat("a", 600), Evidence: "x", About: []string{"job:typo"}}
	_, err := m.Remember(ctx, in)
	if err == nil || !strings.Contains(err.Error(), "text has 617") || !strings.Contains(err.Error(), "job:typo") {
		t.Fatalf("the refusal lacks a problem: %v", err)
	}
	find := func() []Fact {
		t.Helper()
		out, err := m.Recall(context.Background(), Query{Query: "disk"})
		if err != nil {
			t.Fatal(err)
		}
		facts, _ := out.([]Fact)
		return facts
	}
	if _, err := os.Stat(filepath.Join(dir, "facts.json")); err == nil || len(find()) != 0 || task.saved != 0 {
		t.Errorf("the refused fact was saved: %v, %d of the task's facts used", find(), task.saved)
	}
	in.Text, in.About = "the disk is full", []string{"job:registry"}
	if _, err := m.Remember(ctx, in); err != nil {
		t.Fatal(err)
	}
	if got := find(); len(got) != 1 || got[0].Text != in.Text {
		t.Errorf("the corrected fact is not there: %+v", got)
	}
}
func TestRecalledEvidenceIsPrivateWhenItHoldsACopy(t *testing.T) {
	const line = "out of memory killed process web"
	for _, c := range []struct {
		name          string
		own, sawLine  bool
		evidence      string
		countsAsShown bool
	}{
		{"an agent that keeps logs as evidence", false, false, line, true},
		{"its own words", true, false, line, false},
		{"copied text", true, true, "It says: " + line, true},
	} {
		dir := t.TempDir()
		m := openTest(t, dir)
		m.Terms.OwnEvidence = c.own
		ctx, task := Begin(context.Background(), "s")
		if c.sawLine {
			task.Shown.Add(line)
		}
		if _, err := m.Remember(ctx, Note{Text: "The limit is too low.", Evidence: c.evidence, About: []string{"job:web"}}); err != nil {
			t.Fatal(err)
		}
		m.Close()
		m = openTest(t, dir)
		m.Terms.OwnEvidence = c.own
		later, run := Begin(context.Background(), "later")
		if _, err := m.Recall(later, Query{Query: "limit", About: "job:web"}); err != nil {
			t.Fatal(err)
		}
		if got := run.Shown.CopiedIn(line); got != c.countsAsShown {
			t.Errorf("%s: counts as shown text: %v", c.name, got)
		}
	}
}
