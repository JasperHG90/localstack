package analyst

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"os"
	"path/filepath"
	"slices"
	"sync"
	"time"
)

// maxCallsADay is for one day in UTC, over all experiments and playground runs.
const maxCallsADay = 300

// budget counts the model calls that OpenObserve makes for the analyst. The count is in a
// file, so that a restart does not start it again.
type budget struct {
	mu   sync.Mutex
	path string
}

type spent struct {
	At    time.Time `json:"at"`
	Calls int       `json:"calls"`
}

func newBudget(dir string) *budget { return &budget{path: filepath.Join(dir, "model-calls.json")} }

// read fails on a file it cannot read: an unknown count is not zero.
func (b *budget) read() ([]spent, error) {
	body, err := os.ReadFile(b.path)
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	var out []spent
	if err == nil {
		err = json.Unmarshal(body, &out)
	}
	if err != nil {
		slog.Error("model calls not read", "error", err)
		return nil, errors.New("the count of today's model calls could not be read, so nothing was started. The operator must look at " + b.path)
	}
	return out, nil
}

// spend counts the calls before they are made. They stay counted when the request then
// fails, because OpenObserve may have started them.
func (b *budget) spend(calls int) error {
	b.mu.Lock()
	defer b.mu.Unlock()
	all, err := b.read()
	if err != nil {
		return err
	}
	now := time.Now().UTC()
	today := 0
	for _, s := range all {
		if s.At.UTC().Format(time.DateOnly) == now.Format(time.DateOnly) {
			today += s.Calls
		}
	}
	if today+calls > maxCallsADay {
		return fmt.Errorf("not started: %d model calls are used today, this takes %d, and the limit is %d a day (UTC)", today, calls, maxCallsADay)
	}
	all = slices.DeleteFunc(all, func(s spent) bool { return now.Sub(s.At) > 7*day })
	if err := writeJSON(b.path, append(all, spent{now, calls})); err != nil {
		slog.Error("model calls not counted", "error", err)
		return errors.New("the model calls could not be counted, so nothing was started")
	}
	return nil
}

// since returns the calls after a moment.
func (b *budget) since(at time.Time) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	all, err := b.read()
	calls := 0
	for _, s := range all {
		if s.At.After(at) {
			calls += s.Calls
		}
	}
	return calls, err
}

// writeJSON replaces the file in one step, so that a crash leaves the old one.
func writeJSON(path string, value any) error {
	body, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	if err := os.WriteFile(path+".new", body, 0o600); err != nil {
		return err
	}
	return os.Rename(path+".new", path)
}
