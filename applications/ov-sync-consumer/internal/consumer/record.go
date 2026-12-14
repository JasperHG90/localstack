package consumer

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/minio/minio-go/v7"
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
	// Location is where OpenViking holds a delivered version, as its
	// response said, and the contested URI of a collision.
	Location string `json:"location,omitempty"`
	// Carried marks a pending entry the first start took from the old
	// record bucket (see CarryOver).
	Carried bool `json:"carried,omitempty"`
	// Push is a push manifest's progress; nil for any other key.
	Push *PushState `json:"push,omitempty"`
}

// PushState is how far a push manifest's sessions got. Chunks holds one entry
// per session, saved before the session gets its first message. FirstAttempt
// numbers the first sessions of this version, above every attempt an earlier
// version of the manifest used, so no session id is used twice. Session ids
// hold no version, so that guarantee lasts only as long as the entry: a
// manifest whose entry is lost, deleted with the manifest or left behind by a
// move to a new record bucket, reuses its old ids and counts a chunk whose
// old commit task OpenViking still lists as delivered.
type PushState struct {
	Chunks       []PushChunk `json:"chunks,omitempty"`
	FirstAttempt int         `json:"first_attempt,omitempty"`
}

// PushChunk is one session of a push. A failed extraction moves it to the
// next attempt, which is a new session.
type PushChunk struct {
	Session string `json:"session"`
	Attempt int    `json:"attempt"`
	// Task is the commit's extraction task, once the commit was sent.
	Task string `json:"task,omitempty"`
	Done bool   `json:"done,omitempty"`
}

const (
	outcomeDelivered = "delivered"
	outcomeRefused   = "refused"
	outcomePending   = "pending"
	outcomeFailed    = "failed"
	outcomeSkipped   = "skipped"
	// outcomeCollision is a key that maps to the URI another key in the
	// bucket holds, so it is not sent (see owner).
	outcomeCollision = "collision"
	// outcomeQueued is a push manifest the push goroutine has yet to send.
	outcomeQueued = "queued"
)

// retryAfter is how long after its 1st to 4th failed send a pending version
// waits before either path may send it again. The 5th failure makes it
// failed, so no version is sent more than five times (operator, 2026-12-01).
var retryAfter = []time.Duration{15 * time.Minute, time.Hour, 6 * time.Hour, 24 * time.Hour}

// settled says whether d holds version etag in a state no send may change at
// now: any outcome but pending or collision, or pending and not yet due. A
// collision is judged again each time, so the key is sent once the key that
// holds its URI leaves the bucket.
func (d Delivery) settled(etag string, now time.Time) bool {
	return d.ETag == etag && d.Outcome != outcomeCollision && (d.Outcome != outcomePending || now.Before(d.NotBefore))
}

// holds says whether the key with entry d has the claim to its URI: any
// outcome but collision. A refused, failed or blank later version keeps the
// claim, so the owner never moves to a colliding key while the owner is in
// the bucket.
func (d Delivery) holds() bool {
	return d.Outcome != outcomeCollision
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

// carryOverMark is the record entry that says CarryOver has run. It starts
// with a NUL byte, which no bucket key holds, so it sits under no prefix and
// prune never sees it.
const carryOverMark = "\x00carried-over"

// CarryOver takes, once, from old, the record bucket before
// OV_SYNC_DELIVERED_V2, each pending entry whose ETag matches the object the
// bucket holds now, with its failure count and retry time, marked Carried.
// Nothing else is read from old: the old consumer addressed renamed files by
// their raw names, so its delivered entries say nothing about what
// OpenViking holds. A pending entry is the one thing catch-up cannot
// rebuild, because the event for that version was already acked. old is nil
// when there is no old bucket.
func (c *Consumer) CarryOver(ctx context.Context, old Record) error {
	if _, done, err := c.Record.Get(ctx, carryOverMark); done || err != nil {
		return err
	}
	if old != nil {
		keys, err := old.Keys(ctx)
		if err != nil {
			return fmt.Errorf("old record: %w", err)
		}
		for _, key := range keys {
			if err := c.carry(ctx, old, key); err != nil {
				return err
			}
		}
	}
	return c.Record.Put(ctx, carryOverMark, Delivery{Outcome: "carried-over"})
}

func (c *Consumer) carry(ctx context.Context, old Record, key string) error {
	d, ok, err := old.Get(ctx, key)
	if err != nil {
		return fmt.Errorf("old record %s: %w", key, err)
	}
	if !ok || d.Outcome != outcomePending {
		return nil
	}
	if _, _, mapped := c.Map.Resolve(key); !mapped {
		return nil
	}
	if _, has, err := c.Record.Get(ctx, key); has || err != nil {
		return err
	}
	info, err := c.S3.StatObject(ctx, c.Bucket, key, minio.StatObjectOptions{})
	if isNoSuchKey(err) {
		return nil
	}
	if err != nil {
		return fmt.Errorf("stat %s: %w", key, err)
	}
	if info.ETag != d.ETag {
		return nil
	}
	c.Log.Info("pending entry carried over from the old record", "key", key, "failures", d.Failures, "not_before", d.NotBefore)
	return c.Record.Put(ctx, key, Delivery{ETag: d.ETag, Outcome: outcomePending, Failures: d.Failures, NotBefore: d.NotBefore, Carried: true})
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
