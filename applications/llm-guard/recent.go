package main

import (
	"crypto/sha256"
	"sync"
	"time"
)

const (
	// Outlives the gateway's three attempts of 120 seconds.
	keepVerdict = 7 * time.Minute
	// Covers a quick retry, and soon asks a model that came back.
	keepFailure = 10 * time.Second
)

// Recent remembers the outcome for a text. The gateway asks again on every
// retry of a call, and each ask could wait the whole timeout.
type Recent struct {
	mu   sync.Mutex
	seen map[[sha256.Size]byte]outcome
}

type outcome struct {
	verdict verdict
	failed  bool
	until   time.Time
}

func (r *Recent) get(text string) (outcome, bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	o, ok := r.seen[sha256.Sum256([]byte(text))]
	return o, ok && time.Now().Before(o.until)
}

func (r *Recent) put(text string, v verdict, failed bool) {
	keep := keepVerdict
	if failed {
		keep = keepFailure
	}
	now := time.Now()
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.seen == nil {
		r.seen = map[[sha256.Size]byte]outcome{}
	}
	for key, o := range r.seen {
		if now.After(o.until) {
			delete(r.seen, key)
		}
	}
	r.seen[sha256.Sum256([]byte(text))] = outcome{verdict: v, failed: failed, until: now.Add(keep)}
}
