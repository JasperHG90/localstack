package consumer

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/nats-io/nats.go/jetstream"
)

// Delivery is what the consumer last did with one version of a bucket key.
// A pending version also carries how many sends of it failed and when the
// next may happen.
type Delivery struct {
	ETag      string    `json:"etag"`
	Outcome   string    `json:"outcome"`
	Failures  int       `json:"failures,omitempty"`
	NotBefore time.Time `json:"not_before,omitzero"`
}

const (
	outcomeDelivered = "delivered"
	outcomeRefused   = "refused"
	outcomePending   = "pending"
	outcomeFailed    = "failed"
	outcomeSkipped   = "skipped"
)

// retryAfter is how long after its 1st to 4th failed send a pending version
// waits before either path may send it again. The 5th failure makes it
// failed, so no version is sent more than five times (operator, 2026-12-01).
var retryAfter = []time.Duration{15 * time.Minute, time.Hour, 6 * time.Hour, 24 * time.Hour}

// settled says whether d holds version etag in a state no send may change at
// now: any outcome but pending, or pending and not yet due.
func (d Delivery) settled(etag string, now time.Time) bool {
	return d.ETag == etag && (d.Outcome != outcomePending || now.Before(d.NotBefore))
}

// afterFailure is the record of version etag once one more send of it failed
// at now, given prev, the entry before it. A new ETag starts afresh.
func afterFailure(prev Delivery, hadPrev bool, etag string, now time.Time) Delivery {
	n := 1
	if hadPrev && prev.ETag == etag && prev.Outcome == outcomePending {
		n = prev.Failures + 1
	}
	if n > len(retryAfter) {
		return Delivery{ETag: etag, Outcome: outcomeFailed, Failures: n}
	}
	return Delivery{ETag: etag, Outcome: outcomePending, Failures: n, NotBefore: now.Add(retryAfter[n-1])}
}

// Record keeps a Delivery per bucket key.
type Record interface {
	Get(ctx context.Context, key string) (Delivery, bool, error)
	Put(ctx context.Context, key string, d Delivery) error
	Delete(ctx context.Context, key string) error
	Keys(ctx context.Context) ([]string, error)
}

// KVRecord keeps the record in a NATS key-value bucket. A bucket key is
// base64url-encoded, since NATS allows only `[-/_=.a-zA-Z0-9]` in its keys.
type KVRecord struct {
	KV jetstream.KeyValue
}

func kvKey(key string) string { return base64.RawURLEncoding.EncodeToString([]byte(key)) }

func (r KVRecord) Get(ctx context.Context, key string) (Delivery, bool, error) {
	e, err := r.KV.Get(ctx, kvKey(key))
	if errors.Is(err, jetstream.ErrKeyNotFound) {
		return Delivery{}, false, nil
	}
	if err != nil {
		return Delivery{}, false, err
	}
	var d Delivery
	if err := json.Unmarshal(e.Value(), &d); err != nil {
		return Delivery{}, false, fmt.Errorf("record %s: %w", key, err)
	}
	return d, true, nil
}

func (r KVRecord) Put(ctx context.Context, key string, d Delivery) error {
	raw, err := json.Marshal(d)
	if err != nil {
		return err
	}
	_, err = r.KV.Put(ctx, kvKey(key), raw)
	return err
}

func (r KVRecord) Delete(ctx context.Context, key string) error {
	err := r.KV.Delete(ctx, kvKey(key))
	if errors.Is(err, jetstream.ErrKeyNotFound) {
		return nil
	}
	return err
}

func (r KVRecord) Keys(ctx context.Context) ([]string, error) {
	lister, err := r.KV.ListKeys(ctx)
	if err != nil {
		return nil, err
	}
	var keys []string
	for k := range lister.Keys() {
		raw, err := base64.RawURLEncoding.DecodeString(k)
		if err != nil {
			_ = lister.Stop()
			return nil, fmt.Errorf("record key %q: %w", k, err)
		}
		keys = append(keys, string(raw))
	}
	return keys, ctx.Err()
}
