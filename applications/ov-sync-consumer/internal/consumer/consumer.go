// Package consumer reads filer events from JetStream and makes OpenViking
// match the bucket.
//
// The webhook delivers out of order, so an event only says "look at this
// file now": the consumer reads the object's current state and writes or
// deletes the file to match, whatever the event type was.
package consumer

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"sort"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/minio/minio-go/v7"
	"github.com/nats-io/nats.go"
	"github.com/nats-io/nats.go/jetstream"
	"golang.org/x/time/rate"

	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/stream"
)

const (
	durable     = "ov-sync-consumer"
	errorHeader = "Ov-Sync-Error"
)

type Consumer struct {
	S3     *minio.Client
	Bucket string
	OV     *OpenViking
	Map    Mapping
	// Pool is how many events are handled at once. OV.MaxInFlight, set to
	// the same number, bounds OpenViking requests in flight.
	Pool int
	// Limit paces events. Each OpenViking write regenerates folder summaries
	// with a VLM call, so this is what bounds that cost.
	Limit *rate.Limiter
	// MaxTries is how many deliveries an event gets before it moves to the
	// dead-letter subject.
	MaxTries int
	Backoff  func(delivered uint64) time.Duration
	AckWait  time.Duration
	Log      *slog.Logger
	// Record holds the version of each key last handled, so no version is
	// sent twice.
	Record Record
	// Now is the clock the delivery record's retry times use; nil means
	// time.Now.
	Now func() time.Time
	// TaskPoll is how often the push path asks after a commit's extraction
	// task, and TaskWait how long it waits for one before it counts the send
	// as failed. Zero means 5 s and 15 minutes.
	TaskPoll, TaskWait time.Duration

	// pushWake tells RunPushes a push was queued.
	pushOnce sync.Once
	pushWake chan struct{}

	// A recursive folder delete takes the lock alone, so no write can land
	// in a folder between the check that it is empty and its deletion.
	tree sync.RWMutex
	// keys orders work on one OpenViking file, so a worker that read the
	// object earlier cannot write after one that read it later. A key is
	// always taken before tree and never while holding it, and nobody holds
	// two keys, so a folder delete cannot wait on a key held by a worker that
	// is waiting on the folder delete.
	keys keyLocks
}

// keyLocks is a mutex per key. An entry lives only while someone holds or
// waits on it, so the map stays as small as the work in flight.
type keyLocks struct {
	mu sync.Mutex
	m  map[string]*keyLock
}

type keyLock struct {
	mu    sync.Mutex
	users int
}

func (k *keyLocks) lock(key string) (unlock func()) {
	k.mu.Lock()
	if k.m == nil {
		k.m = map[string]*keyLock{}
	}
	l := k.m[key]
	if l == nil {
		l = &keyLock{}
		k.m[key] = l
	}
	l.users++
	k.mu.Unlock()

	l.mu.Lock()
	return func() {
		l.mu.Unlock()
		k.mu.Lock()
		if l.users--; l.users == 0 {
			delete(k.m, key)
		}
		k.mu.Unlock()
	}
}

// Backoff doubles from base per delivery, up to max.
func Backoff(base, max time.Duration) func(uint64) time.Duration {
	return func(delivered uint64) time.Duration {
		d := base
		for i := uint64(1); i < delivered && d < max; i++ {
			d *= 2
		}
		return min(d, max)
	}
}

// Run handles events until ctx ends, Pool at a time.
func (c *Consumer) Run(ctx context.Context, js jetstream.JetStream) error {
	s, err := stream.Ensure(ctx, js)
	if err != nil {
		return fmt.Errorf("stream: %w", err)
	}
	cons, err := s.CreateOrUpdateConsumer(ctx, jetstream.ConsumerConfig{
		Durable:       durable,
		FilterSubject: stream.EventsSubject,
		AckPolicy:     jetstream.AckExplicitPolicy,
		AckWait:       c.AckWait,
		MaxDeliver:    c.MaxTries,
		MaxAckPending: c.Pool * 4,
	})
	if err != nil {
		return fmt.Errorf("consumer: %w", err)
	}
	var wg sync.WaitGroup
	for range c.Pool {
		wg.Go(func() { c.work(ctx, js, cons) })
	}
	wg.Wait()
	return nil
}

func (c *Consumer) work(ctx context.Context, js jetstream.JetStream, cons jetstream.Consumer) {
	for ctx.Err() == nil {
		wait, cancel := context.WithTimeout(ctx, 5*time.Second)
		batch, err := cons.Fetch(1, jetstream.FetchContext(wait))
		if err != nil {
			cancel()
			if ctx.Err() == nil {
				c.Log.Warn("fetch failed", "err", err)
				time.Sleep(time.Second)
			}
			continue
		}
		for m := range batch.Messages() {
			c.handle(ctx, js, m)
		}
		cancel()
	}
}

func (c *Consumer) handle(ctx context.Context, js jetstream.JetStream, m jetstream.Msg) {
	stop := c.keepAlive(m)
	err := c.HandleEvent(ctx, m.Data())
	stop()
	if err == nil {
		if err := m.DoubleAck(ctx); err != nil {
			c.Log.Warn("ack failed", "err", err)
		}
		return
	}
	var delivered uint64
	if md, mdErr := m.Metadata(); mdErr == nil {
		delivered = md.NumDelivered
	}
	if errors.Is(err, errDeferred) {
		if err := m.DoubleAck(ctx); err != nil {
			c.Log.Warn("ack failed", "err", err)
		}
		return
	}
	if errors.Is(err, errBadEvent) || delivered >= uint64(c.MaxTries) {
		c.Log.Error("dead-lettering event", "delivered", delivered, "err", err)
		c.deadLetter(ctx, js, m, err)
		var ve *versionError
		if errors.As(err, &ve) {
			c.recordFailureLocked(ctx, ve.key, ve.uri, ve.etag)
		}
		_ = m.Term()
		return
	}
	if errors.Is(err, errLockBusy) {
		c.Log.Info("folder busy, retrying later", "delivered", delivered, "err", err)
	} else {
		c.Log.Warn("event failed, retrying", "delivered", delivered, "err", err)
	}
	_ = m.NakWithDelay(c.Backoff(delivered))
}

// keepAlive tells JetStream the event is still being worked on, three times
// per AckWait, until stop is called, so neither a slow add nor a wait on the
// key lock hands the event to a second worker.
func (c *Consumer) keepAlive(m jetstream.Msg) (stop func()) {
	done := make(chan struct{})
	var wg sync.WaitGroup
	wg.Go(func() {
		tick := time.NewTicker(c.AckWait / 3)
		defer tick.Stop()
		for {
			select {
			case <-done:
				return
			case <-tick.C:
				if err := m.InProgress(); err != nil {
					c.Log.Warn("in-progress ack failed", "err", err)
				}
			}
		}
	})
	return func() {
		close(done)
		wg.Wait()
	}
}

// deadLetter copies the event to the dead-letter subject. It does not copy
// the Msg-Id: the stream would drop the copy as a duplicate of the original.
func (c *Consumer) deadLetter(ctx context.Context, js jetstream.JetStream, m jetstream.Msg, cause error) {
	msg := nats.NewMsg(stream.DeadSubject)
	msg.Data = m.Data()
	msg.Header.Set(errorHeader, cause.Error())
	if _, err := js.PublishMsg(ctx, msg); err != nil {
		// Only the copy is lost: handle still records the version as pending.
		c.Log.Error("dead-letter publish failed", "err", err)
	}
}

var errBadEvent = errors.New("bad event")

// errDeferred marks a send that failed and is recorded as pending: the
// delivery record, not JetStream, decides when it is tried again.
var errDeferred = errors.New("send failed, retry deferred")

type event struct {
	Key     string `json:"key"`
	Message struct {
		NewEntry *struct {
			IsDirectory bool `json:"is_directory"`
		} `json:"new_entry"`
		OldEntry *struct {
			IsDirectory bool `json:"is_directory"`
		} `json:"old_entry"`
	} `json:"message"`
}

// HandleEvent applies one filer webhook event. Folder events are skipped: a
// folder in OpenViking follows from the files in it.
func (c *Consumer) HandleEvent(ctx context.Context, data []byte) error {
	var ev event
	if err := json.Unmarshal(data, &ev); err != nil {
		return fmt.Errorf("%w: %v", errBadEvent, err)
	}
	key, ok := strings.CutPrefix(ev.Key, "/buckets/"+c.Bucket+"/")
	if !ok {
		return nil
	}
	if (ev.Message.NewEntry != nil && ev.Message.NewEntry.IsDirectory) ||
		(ev.Message.OldEntry != nil && ev.Message.OldEntry.IsDirectory) {
		return nil
	}
	return c.Apply(ctx, key)
}

// Apply makes OpenViking match the object's current state: an object that
// exists is sent, a missing one is deleted. A push manifest is only queued
// for the push path (see queuePush). It holds the key's URI from
// before the read until OpenViking has the result, and sends a version only
// when the delivery record has not settled it, so catch-up and the event
// path, whichever takes the lock second, send each version once. A send that
// fails is recorded as pending and returns errDeferred.
//
// A key whose URI another key in the bucket owns is recorded as a collision
// and not sent (see owner). A pending entry carried from the old record is
// recorded delivered without a send when OpenViking's copy is newer than the
// object: that upload landed although the old consumer, looking under the raw
// name, counted it as failed.
func (c *Consumer) Apply(ctx context.Context, key string) error {
	if _, ok := c.Map.pushSHA(key); ok {
		return c.queuePush(ctx, key)
	}
	uri, root, ok := c.Map.Resolve(key)
	if !ok {
		return nil
	}
	defer c.keys.lock(uri)()
	if err := c.Limit.Wait(ctx); err != nil {
		return err
	}
	// The tree lock comes before the GET, so the body does not sit idle
	// behind a folder delete. One GET gives the version's ETag and size along
	// with its body, so they always describe the bytes read.
	c.tree.RLock()
	obj, info, _, err := minio.Core{Client: c.S3}.GetObject(ctx, c.Bucket, key, minio.GetObjectOptions{})
	if isNoSuchKey(err) {
		c.tree.RUnlock()
		return c.removeKey(ctx, key, uri, root)
	}
	defer c.tree.RUnlock()
	if err != nil {
		return fmt.Errorf("read %s: %w", key, err)
	}
	defer func() { _ = obj.Close() }()
	done, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	if ok && done.settled(info.ETag, c.now()) {
		return nil
	}
	others, err := c.sameURI(ctx, key, uri)
	if err != nil {
		return err
	}
	if len(others) > 0 {
		own, err := c.owner(ctx, append(others, key))
		if err != nil {
			return err
		}
		if own != key {
			c.markCollision(ctx, key, info.ETag, uri, own, done, ok)
			return nil
		}
	}
	if ok && done.Carried && done.ETag == info.ETag {
		landed, err := c.copySince(ctx, key, uri, info.LastModified)
		if err != nil {
			return err
		}
		if landed {
			c.Log.Info("carried pending version already landed, recorded without a send", "key", key)
			c.remember(ctx, key, Delivery{ETag: info.ETag, Outcome: outcomeDelivered, Location: uri})
			return nil
		}
	}
	head, blank, err := leadingBlank(obj)
	if err != nil {
		return fmt.Errorf("read %s: %w", key, err)
	}
	body := io.MultiReader(bytes.NewReader(head), obj)
	outcome, loc, err := c.send(ctx, key, uri, body, blank, info.Size)
	if err != nil {
		return c.deferSend(ctx, key, uri, info.ETag, err)
	}
	c.remember(ctx, key, Delivery{ETag: info.ETag, Outcome: outcome, Location: loc})
	return nil
}

// sameURI lists the other keys in the bucket that map to uri, the URI of
// key. Only names OpenViking renames can collide, but a raw name and the
// renamed one can sit in different folders of the bucket, so it lists the
// whole prefix.
func (c *Consumer) sameURI(ctx context.Context, key, uri string) ([]string, error) {
	var out []string
	listCtx, cancel := context.WithCancel(ctx)
	defer cancel()
	for obj := range c.S3.ListObjects(listCtx, c.Bucket, minio.ListObjectsOptions{Prefix: prefixOf(key), Recursive: true}) {
		if obj.Err != nil {
			return nil, fmt.Errorf("list bucket: %w", obj.Err)
		}
		if obj.Key == key {
			continue
		}
		if u, _, ok := c.Map.Resolve(obj.Key); ok && u == uri {
			out = append(out, obj.Key)
		}
	}
	return out, nil
}

// owner picks, of keys that all map to one URI, the one that may be sent
// there: the first in byte order whose record entry holds the URI (any
// outcome but collision), or, when none does, the first. So a key already in OpenViking is never replaced by
// one that arrived later, both paths pick the same key, and when the owner
// leaves the bucket the next catch-up pass sends the next key once.
func (c *Consumer) owner(ctx context.Context, keys []string) (string, error) {
	sort.Strings(keys)
	for _, k := range keys {
		d, ok, err := c.Record.Get(ctx, k)
		if err != nil {
			return "", fmt.Errorf("delivery record %s: %w", k, err)
		}
		if ok && d.holds() {
			return k, nil
		}
	}
	return keys[0], nil
}

// markCollision records version etag of key as a collision with own at uri
// and logs it, unless prev, the key's entry, already says so. The caller
// holds the lock on uri.
func (c *Consumer) markCollision(ctx context.Context, key, etag, uri, own string, prev Delivery, hadPrev bool) {
	if hadPrev && prev.Outcome == outcomeCollision && prev.ETag == etag {
		return
	}
	c.Log.Warn("key collides with another at the name OpenViking stores both under, not sent", "key", key, "owner", own, "uri", uri)
	c.remember(ctx, key, Delivery{ETag: etag, Outcome: outcomeCollision, Location: uri})
}

func (c *Consumer) now() time.Time {
	if c.Now == nil {
		return time.Now()
	}
	return c.Now()
}

// deferSend records a failed send of version etag as pending, or failed on
// its fifth failure, and returns errDeferred. When the record cannot take it,
// it returns a versionError instead, so JetStream retries the event and a
// dead letter records the failure. A send cut short by shutdown is not
// counted. The caller holds the key lock.
func (c *Consumer) deferSend(ctx context.Context, key, uri, etag string, err error) error {
	if ctx.Err() != nil {
		return err
	}
	d, recErr := c.recordFailure(ctx, key, etag)
	if recErr != nil {
		return &versionError{key: key, uri: uri, etag: etag, err: errors.Join(err, recErr)}
	}
	switch {
	case d.Outcome == outcomeFailed:
		c.Log.Warn("send failed five times, version given up", "key", key, "err", err)
	case errors.Is(err, errLockBusy):
		c.Log.Info("folder busy, retry deferred", "key", key, "failures", d.Failures, "not_before", d.NotBefore, "err", err)
	default:
		c.Log.Warn("send failed, retry deferred", "key", key, "failures", d.Failures, "not_before", d.NotBefore, "err", err)
	}
	return fmt.Errorf("%w: %w", errDeferred, err)
}

// recordFailure counts one more failed send of key's version etag, unless
// the record already holds a final outcome for it, such as a delivery by
// catch-up that landed while a dead-lettered event's failure went unrecorded.
// The caller holds the key lock.
func (c *Consumer) recordFailure(ctx context.Context, key, etag string) (Delivery, error) {
	prev, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return Delivery{}, err
	}
	if ok && prev.ETag == etag && prev.Outcome != outcomePending && prev.Outcome != outcomeCollision {
		return prev, nil
	}
	d := afterFailure(prev, ok, etag, c.now())
	return d, c.Record.Put(ctx, key, d)
}

// recordFailureLocked is recordFailure for a caller that does not hold the
// key lock. A failure is only logged: the version stays unrecorded, so the
// next event or catch-up pass sends it.
func (c *Consumer) recordFailureLocked(ctx context.Context, key, uri, etag string) {
	defer c.keys.lock(uri)()
	if _, err := c.recordFailure(ctx, key, etag); err != nil {
		c.Log.Warn("delivery record not saved", "key", key, "err", err)
	}
}

// versionError is a failed send of one version of a key that the delivery
// record could not take, so the dead-letter path can record it.
type versionError struct {
	key, uri, etag string
	err            error
}

func (e *versionError) Error() string { return e.err.Error() }
func (e *versionError) Unwrap() error { return e.err }

// remember records d. A failure is only logged: OpenViking already has the
// result, and failing the event would send the version again.
func (c *Consumer) remember(ctx context.Context, key string, d Delivery) {
	if err := c.Record.Put(ctx, key, d); err != nil {
		c.Log.Warn("delivery record not saved", "key", key, "err", err)
	}
}

// send hands one version to OpenViking and says how that went and, for a
// delivery, where OpenViking holds it. The caller holds the tree lock for
// reading. A blank object is skipped, since OpenViking refuses it with 400
// (spike:ov-sync-consumer-catchup-loop/1).
func (c *Consumer) send(ctx context.Context, key, uri string, body io.Reader, blank bool, size int64) (outcome, loc string, err error) {
	if blank {
		c.Log.Info("blank file skipped", "key", key)
		return outcomeSkipped, "", nil
	}
	if isUpload(key) {
		return c.upload(ctx, key, uri, body, size)
	}
	return c.write(ctx, key, uri, body)
}

// located is where OpenViking says it stored key: got, its response, or the
// predicted uri when the response gave none. A response that differs from
// the prediction is logged, and the response wins.
func (c *Consumer) located(key, uri, got string) string {
	got = strings.TrimSuffix(got, "/")
	if got == "" {
		return uri
	}
	if got != uri {
		c.Log.Warn("OpenViking stored the file somewhere other than predicted", "key", key, "predicted", uri, "stored", got)
	}
	return got
}

// write sends a text object through content/write. One that is not valid
// UTF-8 is skipped, since the JSON write would turn its bytes into U+FFFD.
func (c *Consumer) write(ctx context.Context, key, uri string, body io.Reader) (outcome, loc string, err error) {
	raw, err := io.ReadAll(body)
	if err != nil {
		return "", "", fmt.Errorf("read %s: %w", key, err)
	}
	if !utf8.Valid(raw) {
		c.Log.Info("binary file skipped", "key", key)
		return outcomeSkipped, "", nil
	}
	got, err := c.ovWrite(ctx, uri, string(raw))
	if isRefusal(err) {
		c.Log.Warn("OpenViking refused the file", "key", key, "err", err)
		return outcomeRefused, "", nil
	}
	if err != nil {
		return "", "", fmt.Errorf("write %s: %w", uri, err)
	}
	return outcomeDelivered, c.located(key, uri, got), nil
}

// upload adds the object into the folder uri, which it owns. The file name
// and source_name are the key's own base name, not uri's: OpenViking's
// 50-character cut can drop the extension its parser chooses by
// (spike:ov-sync-consumer-real-names/1). A plain file at uri, the damaged
// copy an old text write left, goes first: only a plain file, since a
// non-recursive delete of a folder is refused with 412
// (spike:ov-sync-consumer-binary-upload/8).
//
// When the add fails or the client gives up, a file under uri at least as
// new as the add's start shows OpenViking stored this version anyway: a 500
// that stored files, or an add that outlasted the client
// (spike:ov-sync-consumer-catchup-loop/3, /4). An older file is the last
// version's, so a failed update is retried. ls gives times to the second, so
// an add never starts in the second the folder's newest file was written.
func (c *Consumer) upload(ctx context.Context, key, uri string, body io.Reader, size int64) (outcome, loc string, err error) {
	siblings, _, err := c.OV.List(ctx, parent(uri))
	if err != nil {
		return "", "", err
	}
	for _, e := range siblings {
		if e.URI == uri && !e.IsDir {
			if err := c.ovDelete(ctx, uri, false); err != nil {
				return "", "", fmt.Errorf("delete old copy %s: %w", uri, err)
			}
		}
	}
	newest, err := c.newestFile(ctx, uri)
	if err != nil {
		return "", "", err
	}
	if next := newest.Add(time.Second); time.Now().Before(next) {
		select {
		case <-ctx.Done():
			return "", "", ctx.Err()
		case <-time.After(time.Until(next)):
		}
	}
	start := time.Now()
	got, err := c.ovUpload(ctx, uri, base(key), body, size)
	if err == nil {
		return outcomeDelivered, c.located(key, uri, got), nil
	}
	err = fmt.Errorf("upload %s: %w", uri, err)
	stored, listErr := c.storedSince(ctx, uri, start)
	if listErr != nil {
		return "", "", errors.Join(err, listErr)
	}
	if stored {
		c.Log.Info("add failed but OpenViking stored the file", "key", key, "uri", uri, "err", err)
		return outcomeDelivered, uri, nil
	}
	if isRefusal(err) {
		c.Log.Warn("OpenViking refused the file", "key", key, "err", err)
		return outcomeRefused, "", nil
	}
	return "", "", err
}

// storedSince says whether folder holds a file modified at or after start.
// ls gives times to the second, so start is cut to the second too. The
// consumer and OpenViking run on one host, so they share a clock.
func (c *Consumer) storedSince(ctx context.Context, folder string, start time.Time) (bool, error) {
	newest, err := c.newestFile(ctx, folder)
	return err == nil && !newest.Before(start.Truncate(time.Second)), err
}

// newestFile is the modTime of the newest file under folder at any depth,
// or the zero time when it holds none.
func (c *Consumer) newestFile(ctx context.Context, folder string) (time.Time, error) {
	entries, err := c.OV.Walk(ctx, folder)
	if err != nil {
		return time.Time{}, err
	}
	var newest time.Time
	for _, e := range files(entries) {
		if m := e.modified(); m.After(newest) {
			newest = m
		}
	}
	return newest, nil
}

// maxBlankScan bounds the leading whitespace leadingBlank keeps in memory.
// Past it the object counts as not blank, and OpenViking's 400 for a blank
// file is recorded as a refusal.
const maxBlankScan = 1 << 20

// leadingBlank reads r up to its first byte that is not whitespace and
// returns what it read. blank is true when r holds no such byte.
func leadingBlank(r io.Reader) (head []byte, blank bool, err error) {
	buf := make([]byte, 32<<10)
	for len(head) < maxBlankScan {
		n, err := r.Read(buf)
		head = append(head, buf[:n]...)
		if len(bytes.TrimSpace(buf[:n])) > 0 {
			return head, false, nil
		}
		if err == io.EOF {
			return head, true, nil
		}
		if err != nil {
			return nil, false, err
		}
	}
	return head, false, nil
}

// removeKey deletes what a key that left the bucket has in OpenViking, at
// its recorded location, then its delivery record entry, so the same bytes
// put back are sent again. A key recorded as a collision holds nothing, and
// while another key in the bucket maps to uri the file stays for that key:
// the next catch-up pass sends it over the top (see owner), so nothing is
// deleted that a key still in the bucket wants.
func (c *Consumer) removeKey(ctx context.Context, key, uri, root string) error {
	done, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	others, err := c.sameURI(ctx, key, uri)
	if err != nil {
		return err
	}
	loc := uri
	if ok && done.Location != "" && strings.HasPrefix(done.Location, root) {
		loc = done.Location
	}
	switch {
	case ok && done.Outcome == outcomeCollision:
	case len(others) > 0:
		c.Log.Info("key left the bucket, its file stays for another key that maps to it", "key", key, "uri", uri, "others", others)
	case isUpload(key):
		err = c.removeFolder(ctx, loc, root)
	default:
		err = c.remove(ctx, loc, root)
	}
	if err != nil {
		return err
	}
	if err := c.Record.Delete(ctx, key); err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	return nil
}

func isNoSuchKey(err error) bool {
	return err != nil && minio.ToErrorResponse(err).Code == minio.NoSuchKey
}

// remove deletes the file at uri, then every folder above it, up to the
// mapped root, that the delete left holding only OpenViking's own summaries.
func (c *Consumer) remove(ctx context.Context, uri, root string) error {
	c.tree.RLock()
	err := c.ovDelete(ctx, uri, false)
	c.tree.RUnlock()
	if err != nil {
		return fmt.Errorf("delete %s: %w", uri, err)
	}
	c.tree.Lock()
	defer c.tree.Unlock()
	return c.removeEmptyFrom(ctx, parent(uri), root)
}

// removeFolder deletes an upload's folder uri with everything OpenViking made
// in it, then the emptied folders above. The folder stays listed for good as
// a ghost with no files (spike:ov-sync-consumer-catchup-loop/3), so a folder
// with no files counts as gone and is not deleted again.
func (c *Consumer) removeFolder(ctx context.Context, uri, root string) error {
	c.tree.RLock()
	entries, err := c.OV.Walk(ctx, uri)
	if err == nil && len(files(entries)) > 0 {
		err = c.ovDelete(ctx, uri, true)
	}
	c.tree.RUnlock()
	if err != nil {
		return fmt.Errorf("delete %s: %w", uri, err)
	}
	c.tree.Lock()
	defer c.tree.Unlock()
	return c.removeEmptyFrom(ctx, parent(uri), root)
}

// removeEmptyFrom removes dir and each folder above it, up to the mapped
// root, while it holds no file. The caller holds the tree lock.
func (c *Consumer) removeEmptyFrom(ctx context.Context, dir, root string) error {
	top := strings.TrimSuffix(root, "/")
	for ; strings.HasPrefix(dir, top+"/"); dir = parent(dir) {
		removed, err := c.removeIfEmpty(ctx, dir)
		if err != nil {
			return fmt.Errorf("%w: %w", errFolderLeft, err)
		}
		if !removed {
			return nil
		}
	}
	return nil
}

// parent is the folder above uri. Not path.Dir, which would fold the `//`
// in `viking://`.
func parent(uri string) string {
	return uri[:max(strings.LastIndex(uri, "/"), 0)]
}

func base(uri string) string {
	return uri[strings.LastIndex(uri, "/")+1:]
}

func isSummary(dir, uri string) bool {
	return uri == dir+"/.abstract.md" || uri == dir+"/.overview.md"
}

// removeIfEmpty removes dir when it holds no file at any depth, only
// OpenViking's summaries and folders with nothing in them. OpenViking 0.5.6
// leaves every recursively deleted folder listed for good with nothing in it
// (spike:ov-sync-consumer-real-names/1), text folders too, so a folder that
// lists nothing but empty folders is a ghost that counts as gone and is not
// deleted again. Otherwise it deletes dir with recursive=true and checks by
// listing it again that nothing is left. removed is true when dir is gone.
func (c *Consumer) removeIfEmpty(ctx context.Context, dir string) (removed bool, err error) {
	file, held, err := c.contents(ctx, dir)
	if err != nil || file {
		return false, err
	}
	if !held {
		return true, nil
	}
	if err := c.ovDelete(ctx, dir, true); err != nil {
		return false, fmt.Errorf("delete folder %s: %w", dir, err)
	}
	if _, held, err = c.contents(ctx, dir); err != nil {
		return false, err
	}
	if held {
		return false, fmt.Errorf("folder %s still holds entries after its delete", dir)
	}
	return true, nil
}

// contents says whether dir holds a file at any depth, stopping at the first
// it finds, and whether it holds anything but folders, summaries included.
func (c *Consumer) contents(ctx context.Context, dir string) (file, held bool, err error) {
	entries, _, err := c.OV.List(ctx, dir)
	if err != nil {
		return false, false, err
	}
	var subs []string
	for _, e := range entries {
		if e.IsDir {
			subs = append(subs, e.URI)
			continue
		}
		held = true
		if !isSummary(dir, e.URI) {
			return true, true, nil
		}
	}
	for _, sub := range subs {
		f, a, err := c.contents(ctx, sub)
		if err != nil || f {
			return f, true, err
		}
		held = held || a
	}
	return false, held, nil
}

// ovWrite, ovUpload and ovDelete make every change the consumer makes in
// OpenViking, and each logs the change once it succeeds, so the log counts
// what OpenViking received.
func (c *Consumer) ovWrite(ctx context.Context, uri, content string) (string, error) {
	got, err := c.OV.Write(ctx, uri, content)
	if err == nil {
		c.Log.Info("OpenViking file written", "uri", uri)
	}
	return got, err
}

func (c *Consumer) ovUpload(ctx context.Context, folder, name string, body io.Reader, size int64) (string, error) {
	got, err := c.OV.Upload(ctx, folder, name, body, size)
	if err == nil {
		c.Log.Info("OpenViking file uploaded", "uri", folder)
	}
	return got, err
}

func (c *Consumer) ovDelete(ctx context.Context, uri string, recursive bool) error {
	existed, err := c.OV.Delete(ctx, uri, recursive)
	if existed {
		c.Log.Info("OpenViking path deleted", "uri", uri, "recursive", recursive)
	}
	return err
}
