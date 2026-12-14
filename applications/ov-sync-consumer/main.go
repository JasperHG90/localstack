// ov-sync-consumer turns SeaweedFS filer events on the ov-sync bucket into
// OpenViking writes and deletes through NATS JetStream. One binary, three
// subcommands: `receiver` runs beside SeaweedFS and `consumer` on radxa.
// Both are configured through the environment; see the jobspecs. `backfill`
// runs once, by `nomad alloc exec` in the consumer's allocation, so it gets
// the consumer's environment; see the README.
package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/minio/minio-go/v7"
	"github.com/minio/minio-go/v7/pkg/credentials"
	"github.com/nats-io/nats.go"
	"github.com/nats-io/nats.go/jetstream"
	"golang.org/x/time/rate"

	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/consumer"
	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/receiver"
	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/stream"
)

func main() {
	log := slog.New(slog.NewTextHandler(os.Stderr, nil))
	args := map[string]int{"receiver": 2, "consumer": 2, "backfill": 4}
	if len(os.Args) < 2 || len(os.Args) != args[os.Args[1]] {
		fmt.Fprintln(os.Stderr, "usage: ov-sync-consumer receiver|consumer|backfill <owner>/<repo>/ <backup-dir>")
		os.Exit(2)
	}
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	var err error
	switch os.Args[1] {
	case "receiver":
		err = runReceiver(ctx, log)
	case "consumer":
		err = runConsumer(ctx, log)
	case "backfill":
		err = runBackfill(ctx, log, os.Args[2], os.Args[3])
	}
	if err != nil {
		log.Error("exiting", "err", err)
		os.Exit(1)
	}
}

func runReceiver(ctx context.Context, log *slog.Logger) error {
	addr := env("RECEIVER_ADDR", "127.0.0.1:20500")
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		return err
	}
	log.Info("receiver listening", "addr", addr)
	return receiver.Serve(ctx, ln, receiver.Config{
		NATSURL:        must("NATS_URL"),
		TokenFile:      must("RECEIVER_TOKEN_FILE"),
		PublishTimeout: 3 * time.Second,
		Log:            log,
	})
}

// newConsumer builds the consumer from the environment, without its
// delivery record.
func newConsumer(log *slog.Logger) (*consumer.Consumer, error) {
	mapping, err := consumer.LoadMapping(must("OV_SYNC_MAP_FILE"))
	if err != nil {
		return nil, err
	}
	s3Endpoint := must("S3_ENDPOINT")
	roleARN := must("AWS_ROLE_ARN")
	// minio-go's web identity exchange: the Nomad workload JWT for an hour of
	// SeaweedFS credentials under this job's own role.
	creds, err := credentials.NewSTSWebIdentity("http://"+s3Endpoint,
		func() (*credentials.WebIdentityToken, error) { return nil, nil },
		credentials.WithWebIdentityTokenFile(must("AWS_WEB_IDENTITY_TOKEN_FILE")),
		func(i *credentials.STSWebIdentity) { i.RoleARN = roleARN },
	)
	if err != nil {
		return nil, err
	}
	s3, err := minio.New(s3Endpoint, &minio.Options{Creds: creds, Region: "us-east-1"})
	if err != nil {
		return nil, err
	}

	perSecond, err := strconv.ParseFloat(env("RATE_PER_SECOND", "2"), 64)
	if err != nil {
		return nil, fmt.Errorf("RATE_PER_SECOND: %w", err)
	}
	pool := envInt("POOL_SIZE", 4)
	return &consumer.Consumer{
		S3:     s3,
		Bucket: env("S3_BUCKET", "ov-sync"),
		OV: &consumer.OpenViking{
			URL:           must("OV_URL"),
			TokenFile:     must("OV_TOKEN_FILE"),
			HTTP:          &http.Client{},
			Timeout:       consumer.DefaultRequestTimeout,
			UploadTimeout: consumer.DefaultUploadTimeout,
			MaxInFlight:   pool,
		},
		Map:   mapping,
		Pool:  pool,
		Limit: rate.NewLimiter(rate.Limit(perSecond), 1),
		// 20 tries, the gap doubling from 2 s to 30 s, span about eight
		// minutes. They retry what fails before a send, such as a bucket
		// read. A failed send is recorded as pending instead, and the
		// delivery record decides when it is tried again.
		MaxTries: envInt("MAX_TRIES", 20),
		Backoff:  consumer.Backoff(2*time.Second, 30*time.Second),
		AckWait:  5 * time.Minute,
		Log:      log,
	}, nil
}

func runConsumer(ctx context.Context, log *slog.Logger) error {
	c, err := newConsumer(log)
	if err != nil {
		return err
	}
	nc, err := nats.Connect(must("NATS_URL"),
		nats.Name("ov-sync-consumer"),
		nats.RetryOnFailedConnect(true),
		nats.MaxReconnects(-1),
		nats.ReconnectWait(2*time.Second),
	)
	if err != nil {
		return err
	}
	defer nc.Close()
	js, err := jetstream.New(nc)
	if err != nil {
		return err
	}
	kv, err := ensureRecord(ctx, js, log)
	if err != nil {
		// It stops trying only when ctx ends, which is a clean shutdown.
		return nil
	}
	c.Record = consumer.KVRecord{KV: kv}
	if err := carryOver(ctx, js, c, log); err != nil {
		return nil
	}

	interval, err := time.ParseDuration(env("CATCHUP_INTERVAL", "15m"))
	if err != nil {
		return fmt.Errorf("CATCHUP_INTERVAL: %w", err)
	}
	go c.RunPushes(ctx)
	go func() {
		for {
			if err := c.CatchUp(ctx); err != nil && ctx.Err() == nil {
				log.Warn("catch-up pass failed", "err", err)
			}
			select {
			case <-ctx.Done():
				return
			case <-time.After(interval):
			}
		}
	}()

	for {
		err := c.Run(ctx, js)
		if ctx.Err() != nil {
			return nil
		}
		log.Warn("consumer stopped, starting again", "err", err)
		select {
		case <-ctx.Done():
			return nil
		case <-time.After(5 * time.Second):
		}
	}
}

// runBackfill sends the `.okf/` Markdown under prefix as memory sessions,
// once, after copying the memory tree into backupDir. It uses the running
// consumer's delivery record, and returns at the first failure: a rerun
// skips the chunks already sent.
func runBackfill(ctx context.Context, log *slog.Logger, prefix, backupDir string) error {
	c, err := newConsumer(log)
	if err != nil {
		return err
	}
	nc, err := nats.Connect(must("NATS_URL"), nats.Name("ov-sync-consumer-backfill"))
	if err != nil {
		return err
	}
	defer nc.Close()
	js, err := jetstream.New(nc)
	if err != nil {
		return err
	}
	kv, err := stream.EnsureRecord(ctx, js)
	if err != nil {
		return err
	}
	c.Record = consumer.KVRecord{KV: kv}
	return c.Backfill(ctx, strings.TrimSuffix(prefix, "/")+"/", backupDir)
}

// ensureRecord creates the delivery record bucket, trying again until NATS
// answers, since nothing may be sent without it.
func ensureRecord(ctx context.Context, js jetstream.JetStream, log *slog.Logger) (jetstream.KeyValue, error) {
	for {
		kv, err := stream.EnsureRecord(ctx, js)
		if err == nil {
			return kv, nil
		}
		log.Warn("delivery record bucket not ready, trying again", "err", err)
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-time.After(5 * time.Second):
		}
	}
}

// carryOver runs consumer.CarryOver against the old record bucket, if there
// is one, trying again until it succeeds, since a pending entry it misses is
// never retried.
func carryOver(ctx context.Context, js jetstream.JetStream, c *consumer.Consumer, log *slog.Logger) error {
	for {
		err := carryOverOnce(ctx, js, c)
		if err == nil {
			return nil
		}
		log.Warn("copying pending entries from the old delivery record failed, trying again", "err", err)
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(5 * time.Second):
		}
	}
}

func carryOverOnce(ctx context.Context, js jetstream.JetStream, c *consumer.Consumer) error {
	kv, err := js.KeyValue(ctx, stream.OldRecordBucket)
	if errors.Is(err, jetstream.ErrBucketNotFound) {
		return c.CarryOver(ctx, nil)
	}
	if err != nil {
		return err
	}
	return c.CarryOver(ctx, consumer.KVRecord{KV: kv})
}

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}

func must(name string) string {
	v := os.Getenv(name)
	if v == "" {
		fmt.Fprintf(os.Stderr, "%s is not set\n", name)
		os.Exit(2)
	}
	return v
}

func envInt(name string, fallback int) int {
	n, err := strconv.Atoi(env(name, strconv.Itoa(fallback)))
	if err != nil || n < 1 {
		fmt.Fprintf(os.Stderr, "%s must be a positive integer\n", name)
		os.Exit(2)
	}
	return n
}
