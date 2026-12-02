// Package stream names the JetStream stream the receiver publishes to and the
// consumer reads from, so both subcommands agree on it.
package stream

import (
	"context"
	"time"

	"github.com/nats-io/nats.go/jetstream"
)

const (
	Name          = "OV_SYNC"
	EventsSubject = "ovsync.events"
	DeadSubject   = "ovsync.dead"
	// RecordBucket is the key-value bucket that holds, per bucket key, the
	// version the consumer last handled, how that went and where OpenViking
	// holds it.
	RecordBucket = "OV_SYNC_DELIVERED_V2"
	// OldRecordBucket is the record before v0.2.1, which addressed renamed
	// files by their raw names. The consumer only reads it, once, for
	// consumer.CarryOver, and never creates it. It stays for a rollback.
	OldRecordBucket = "OV_SYNC_DELIVERED"
)

// Config is the stream the consumer creates. The receiver never creates it,
// so it stays small: until the consumer has run once, the receiver's
// publishes fail and the webhook answers non-2xx.
func Config() jetstream.StreamConfig {
	return jetstream.StreamConfig{
		Name:       Name,
		Subjects:   []string{EventsSubject, DeadSubject},
		Storage:    jetstream.FileStorage,
		Retention:  jetstream.LimitsPolicy,
		Discard:    jetstream.DiscardOld,
		MaxAge:     7 * 24 * time.Hour,
		MaxBytes:   64 << 20,
		Duplicates: 2 * time.Minute,
	}
}

// Ensure creates the stream, or updates it to Config.
func Ensure(ctx context.Context, js jetstream.JetStream) (jetstream.Stream, error) {
	return js.CreateOrUpdateStream(ctx, Config())
}

// EnsureRecord creates the delivery record bucket, or updates it. One entry
// per bucket key, about 100 bytes each.
func EnsureRecord(ctx context.Context, js jetstream.JetStream) (jetstream.KeyValue, error) {
	return js.CreateOrUpdateKeyValue(ctx, jetstream.KeyValueConfig{
		Bucket:   RecordBucket,
		History:  1,
		Storage:  jetstream.FileStorage,
		MaxBytes: 16 << 20,
	})
}
