package consumer

// The push path. CI writes `<owner>/<repo>/_state/pushes/<sha>.json` for a
// push that changed `.okf/` Markdown, and the consumer turns it into
// OpenViking sessions whose commits extract entity memories. A file worker
// only queues the manifest in the delivery record; one goroutine, RunPushes,
// sends the queued manifests one at a time, so a slow extraction never holds
// up the file sync and the push path holds at most one OpenViking request
// slot.

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"sort"
	"strings"
	"time"

	"github.com/minio/minio-go/v7"
)

// pushChunkMax bounds the message text of one session. 70 KB is the largest
// session measured to extract in one call within OpenViking's 120 s model
// timeout, and OpenViking 0.5.6 does not split a session's extraction itself.
const pushChunkMax = 70 * 1024

// pushLinkLine is the one instruction a push session carries. A memory links
// to a file only when the model writes the file's URI into the memory
// (spike:ov-memories-from-pushes/2).
const pushLinkLine = "Keep each memory's source file viking:// URI in the memory text as a link."

// The defaults for Consumer.TaskPoll and Consumer.TaskWait.
const (
	defaultTaskPoll = 5 * time.Second
	defaultTaskWait = 15 * time.Minute
)

// errPushStale says the record entry a push send was saving has changed
// under it: a newer version of the manifest arrived, or the manifest left the
// bucket. The send stops and leaves the entry to whoever changed it.
var errPushStale = errors.New("push record entry changed")

// pushManifest is the manifest the openviking-sync action writes.
type pushManifest struct {
	Subject string `json:"subject"`
	Files   []struct {
		Path   string `json:"path"`
		Change string `json:"change"`
		Text   string `json:"text"`
		Diff   string `json:"diff"`
	} `json:"files"`
}

func pushSession(sha string, chunk, attempt int) string {
	return fmt.Sprintf("push-%s-%d-%d", sha, chunk, attempt)
}

// queuePush records the bucket's version of the push manifest key as queued
// and wakes the push goroutine, unless the record has settled that version.
// It sends nothing to OpenViking. A manifest gone from the bucket loses its
// record entry.
func (c *Consumer) queuePush(ctx context.Context, key string) error {
	defer c.keys.lock(key)()
	info, err := c.S3.StatObject(ctx, c.Bucket, key, minio.StatObjectOptions{})
	if isNoSuchKey(err) {
		return c.Record.Delete(ctx, key)
	}
	if err != nil {
		return fmt.Errorf("stat %s: %w", key, err)
	}
	prev, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	if ok && prev.settled(info.ETag, c.now()) {
		return nil
	}
	d := Delivery{ETag: info.ETag, Outcome: outcomeQueued, Push: &PushState{FirstAttempt: nextAttempt(prev)}}
	if ok && prev.ETag == info.ETag && prev.Push != nil {
		d.Failures, d.Push = prev.Failures, prev.Push
	}
	if err := c.Record.Put(ctx, key, d); err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	c.Log.Info("push queued", "key", key)
	c.wakePushes()
	return nil
}

// nextAttempt is the first attempt number no session of prev used.
func nextAttempt(prev Delivery) int {
	if prev.Push == nil {
		return 0
	}
	n := prev.Push.FirstAttempt
	for _, ch := range prev.Push.Chunks {
		n = max(n, ch.Attempt+1)
	}
	return n
}

// catchUpPush queues a push manifest whose version the record has not
// settled: one whose event was lost, or a pending one now due.
func (c *Consumer) catchUpPush(ctx context.Context, obj object) error {
	d, ok, err := c.Record.Get(ctx, obj.key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", obj.key, err)
	}
	if ok && d.settled(obj.etag, c.now()) {
		return nil
	}
	return c.queuePush(ctx, obj.key)
}

func (c *Consumer) pushWakeChan() chan struct{} {
	c.pushOnce.Do(func() { c.pushWake = make(chan struct{}, 1) })
	return c.pushWake
}

func (c *Consumer) wakePushes() {
	select {
	case c.pushWakeChan() <- struct{}{}:
	default:
	}
}

// RunPushes sends queued pushes until ctx ends: at start, whenever one is
// queued, and every minute in case a pass failed.
func (c *Consumer) RunPushes(ctx context.Context) {
	for {
		if err := c.SendPushes(ctx); err != nil && ctx.Err() == nil {
			c.Log.Warn("push pass failed", "err", err)
		}
		select {
		case <-ctx.Done():
			return
		case <-c.pushWakeChan():
		case <-time.After(time.Minute):
		}
	}
}

// SendPushes sends every queued push, one at a time.
func (c *Consumer) SendPushes(ctx context.Context) error {
	keys, err := c.Record.Keys(ctx)
	if err != nil {
		return fmt.Errorf("delivery record: %w", err)
	}
	sort.Strings(keys)
	var errs []error
	for _, key := range keys {
		if _, ok := c.Map.pushSHA(key); !ok {
			continue
		}
		d, ok, err := c.Record.Get(ctx, key)
		if err != nil {
			errs = append(errs, fmt.Errorf("delivery record %s: %w", key, err))
			continue
		}
		if ok && d.Outcome == outcomeQueued {
			errs = append(errs, c.sendPush(ctx, key))
		}
		if ctx.Err() != nil {
			break
		}
	}
	return errors.Join(errs...)
}

// sendPush sends each session of the manifest at key that has not landed. A
// failure records the push as pending, so the record's backoff decides when
// it is tried again. A send cut short by shutdown is not counted.
func (c *Consumer) sendPush(ctx context.Context, key string) error {
	sha, _ := c.Map.pushSHA(key)
	obj, info, _, err := minio.Core{Client: c.S3}.GetObject(ctx, c.Bucket, key, minio.GetObjectOptions{})
	if isNoSuchKey(err) {
		// Its delete event or catch-up's prune drops the entry.
		return nil
	}
	if err != nil {
		return fmt.Errorf("read %s: %w", key, err)
	}
	raw, err := io.ReadAll(obj)
	_ = obj.Close()
	if err != nil {
		return fmt.Errorf("read %s: %w", key, err)
	}
	chunks, badManifest := c.pushChunks(key, sha, raw)
	d, err := c.startPush(ctx, key, info.ETag, sha, len(chunks))
	if err != nil || d.Outcome != outcomeQueued {
		return c.stale(err)
	}
	if badManifest != nil {
		c.Log.Warn("push manifest unreadable, not sent", "key", key, "err", badManifest)
		d.Outcome = outcomeRefused
		return c.stale(c.savePush(ctx, key, d))
	}
	for i, msgs := range chunks {
		if d.Push.Chunks[i].Done {
			continue
		}
		session := func(attempt int) string { return pushSession(sha, i, attempt) }
		if err := c.sendChunk(ctx, key, session, &d, i, msgs); err != nil {
			if errors.Is(err, errPushStale) || ctx.Err() != nil {
				return c.stale(err)
			}
			return c.pushFailed(ctx, key, d, err)
		}
	}
	d.Outcome, d.Failures, d.NotBefore = outcomeDelivered, 0, time.Time{}
	if err := c.savePush(ctx, key, d); err != nil {
		return c.stale(err)
	}
	c.Log.Info("push delivered", "key", key, "sessions", len(chunks))
	return nil
}

// stale drops errPushStale, which only says someone else now owns the entry.
func (c *Consumer) stale(err error) error {
	if errors.Is(err, errPushStale) {
		return nil
	}
	return err
}

// startPush gives the queued entry for version etag of key one chunk entry
// per session, each with its session id, and saves it before any session is
// sent. When the manifest's chunk count changed, the new chunks start at
// the attempt after every attempt the entry used, so no session id repeats.
// It returns an entry that is not queued when there is nothing to send, or
// when the entry and the object read differ in version: whichever is newer,
// its event or the next catch-up pass queues the bucket's version.
func (c *Consumer) startPush(ctx context.Context, key, etag, sha string, n int) (Delivery, error) {
	defer c.keys.lock(key)()
	d, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return Delivery{}, fmt.Errorf("delivery record %s: %w", key, err)
	}
	if !ok || d.ETag != etag {
		return Delivery{}, nil
	}
	if d.Outcome != outcomeQueued {
		return d, nil
	}
	if d.Push == nil {
		d.Push = &PushState{}
	}
	if len(d.Push.Chunks) != n {
		first := d.Push.FirstAttempt
		if len(d.Push.Chunks) > 0 {
			first = nextAttempt(d)
		}
		d.Push = &PushState{FirstAttempt: first, Chunks: make([]PushChunk, n)}
		for i := range n {
			d.Push.Chunks[i] = PushChunk{Session: pushSession(sha, i, first), Attempt: first}
		}
	}
	return d, c.Record.Put(ctx, key, d)
}

// savePush writes d, unless the entry for key no longer holds d's version.
func (c *Consumer) savePush(ctx context.Context, key string, d Delivery) error {
	defer c.keys.lock(key)()
	cur, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	if !ok || cur.ETag != d.ETag {
		return errPushStale
	}
	if err := c.Record.Put(ctx, key, d); err != nil {
		return fmt.Errorf("delivery record %s: %w", key, err)
	}
	return nil
}

// sendChunk delivers chunk i of d: it opens the chunk's session, sends the
// messages it lacks and commits it, unless an earlier run already committed
// it, then waits for the extraction task. A task that does not complete moves
// the chunk to its next attempt, a new session named by session, which the
// caller saves.
func (c *Consumer) sendChunk(ctx context.Context, key string, session func(attempt int) string, d *Delivery, i int, msgs []string) error {
	ch := &d.Push.Chunks[i]
	if ch.Task == "" {
		task, err := c.OV.CommitTask(ctx, ch.Session)
		if err != nil {
			return fmt.Errorf("session %s: %w", ch.Session, err)
		}
		if task == "" {
			if task, err = c.sendSession(ctx, ch.Session, msgs); err != nil {
				return fmt.Errorf("session %s: %w", ch.Session, err)
			}
		}
		ch.Task = task
		if err := c.savePush(ctx, key, *d); err != nil {
			return err
		}
	}
	status, err := c.waitTask(ctx, ch.Task)
	if errors.Is(err, errNotFound) {
		// OpenViking keeps a completed task for a day and a failed one for a
		// week, so a task it has forgotten most likely completed. Sending the
		// chunk again would extract its memories twice.
		c.Log.Warn("extraction task forgotten by OpenViking, chunk counted as delivered", "session", ch.Session, "task", ch.Task)
		status = "completed"
	} else if err != nil {
		return fmt.Errorf("session %s: %w", ch.Session, err)
	}
	if status == "completed" {
		ch.Done = true
		return c.savePush(ctx, key, *d)
	}
	failed := fmt.Errorf("session %s: extraction task %s %s", ch.Session, ch.Task, status)
	ch.Attempt++
	ch.Session, ch.Task = session(ch.Attempt), ""
	return failed
}

// sendSession opens session id, sends the messages it does not hold yet and
// commits it, returning the extraction task.
func (c *Consumer) sendSession(ctx context.Context, id string, msgs []string) (string, error) {
	have, err := c.OV.OpenSession(ctx, id)
	if err != nil {
		return "", err
	}
	for _, m := range msgs[min(have, len(msgs)):] {
		if err := c.OV.AddMessage(ctx, id, m); err != nil {
			return "", err
		}
	}
	task, err := c.OV.Commit(ctx, id)
	if err == nil {
		c.Log.Info("OpenViking push session committed", "session", id, "messages", len(msgs), "task", task)
	}
	return task, err
}

// waitTask polls task until it ends or TaskWait passes, and returns its
// final status.
func (c *Consumer) waitTask(ctx context.Context, task string) (string, error) {
	wait, poll := c.TaskWait, c.TaskPoll
	if wait == 0 {
		wait = defaultTaskWait
	}
	if poll == 0 {
		poll = defaultTaskPoll
	}
	deadline := time.Now().Add(wait)
	for {
		status, err := c.OV.TaskStatus(ctx, task)
		if err != nil {
			return "", err
		}
		switch status {
		case "completed", "failed", "cancelled":
			return status, nil
		}
		if time.Now().After(deadline) {
			return "", fmt.Errorf("task %s still %s after %v", task, status, wait)
		}
		select {
		case <-ctx.Done():
			return "", ctx.Err()
		case <-time.After(poll):
		}
	}
}

// pushFailed records one more failed send of d as pending, or failed on the
// fifth, keeping its chunks, so the next try reuses each session that has
// not failed.
func (c *Consumer) pushFailed(ctx context.Context, key string, d Delivery, cause error) error {
	d.Failures++
	if d.Failures > len(retryAfter) {
		d.Outcome, d.NotBefore = outcomeFailed, time.Time{}
		c.Log.Warn("push failed five times, given up", "key", key, "err", cause)
	} else {
		d.Outcome, d.NotBefore = outcomePending, c.now().Add(retryAfter[d.Failures-1])
		c.Log.Warn("push send failed, retry deferred", "key", key, "failures", d.Failures, "not_before", d.NotBefore, "err", cause)
	}
	if err := c.stale(c.savePush(ctx, key, d)); err != nil {
		return errors.Join(cause, err)
	}
	return nil
}

// pushChunks turns a manifest into the sessions it is sent in. Every session
// opens with the framing message. Each file gets one message citing its
// OpenViking URI: the diff of a changed file, the whole text of an added one,
// a line for a deleted one, split into sessions by chunkMessages.
func (c *Consumer) pushChunks(key, sha string, raw []byte) ([][]string, error) {
	var m pushManifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	prefix := prefixOf(key)
	framing := fmt.Sprintf("Push %s to %s changed these files: %s\n%s", sha[:7], strings.TrimSuffix(prefix, "/"), m.Subject, pushLinkLine)
	var msgs []string
	for _, f := range m.Files {
		uri, _, ok := c.Map.Resolve(prefix + f.Path)
		if !ok {
			c.Log.Warn("push file maps to no OpenViking URI, left out", "key", key, "path", f.Path)
			continue
		}
		switch f.Change {
		case "added":
			msgs = append(msgs, addedFileMessage(uri, f.Text))
		case "changed":
			msgs = append(msgs, "Changed file "+uri+" (unified diff):\n\n"+f.Diff)
		case "deleted":
			msgs = append(msgs, "File "+uri+" was deleted.")
		default:
			return nil, fmt.Errorf("file %s: unknown change %q", f.Path, f.Change)
		}
	}
	return chunkMessages(framing, msgs), nil
}

// addedFileMessage is the message for a file a session sends whole.
func addedFileMessage(uri, text string) string {
	return "Added file " + uri + " (full text):\n\n" + text
}

// chunkMessages splits msgs into sessions that each open with framing and
// hold at most pushChunkMax bytes, framing included. A message is never
// split, and one over the cap goes alone.
func chunkMessages(framing string, msgs []string) [][]string {
	var chunks [][]string
	cur, size := []string{framing}, len(framing)
	for _, msg := range msgs {
		if len(cur) > 1 && size+len(msg) > pushChunkMax {
			chunks = append(chunks, cur)
			cur, size = []string{framing}, len(framing)
		}
		cur, size = append(cur, msg), size+len(msg)
	}
	if len(cur) > 1 {
		chunks = append(chunks, cur)
	}
	return chunks
}
