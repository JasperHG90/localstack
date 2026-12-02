package consumer

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/rand/v2"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"slices"
	"sort"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/nats-io/nats.go/jetstream"

	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/natstest"
	"github.com/JasperHG90/localstack/applications/ov-sync-consumer/internal/stream"
)

func TestConsumerAppliesCurrentState(t *testing.T) {
	ctx := context.Background()
	const back = "JasperHG90/localstack/docs/back.md"
	const gone = "JasperHG90/localstack/docs/gone.md"
	_, s3 := newFakeS3(t, map[string]string{back: "# back again\n"})
	ov, client := newFakeOV(t)
	ov.seed(projRoot+"/docs/back.md", projRoot+"/docs/gone.md")
	c := newConsumer(s3, client)

	// A delete event for an object that exists again: write, never delete.
	if err := c.HandleEvent(ctx, eventJSON("delete", back)); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.calls(http.MethodDelete, "/api/v1/fs")); n != 0 {
		t.Fatalf("delete event for an existing object sent %d deletes", n)
	}
	writes := ov.calls(http.MethodPost, "/api/v1/content/write")
	if len(writes) != 1 || writes[0].Body["uri"] != projRoot+"/docs/back.md" ||
		writes[0].Body["content"] != "# back again\n" || writes[0].Body["wait"] != true {
		t.Fatalf("want one content/write of back.md with wait true, got %+v", writes)
	}

	// A create event for an object that is gone: delete, never write.
	if err := c.HandleEvent(ctx, eventJSON("create", gone)); err != nil {
		t.Fatal(err)
	}
	if n := ov.writesTo(projRoot + "/docs/gone.md"); n != 0 {
		t.Fatalf("create event for a gone object sent %d writes", n)
	}
	if ov.has(projRoot + "/docs/gone.md") {
		t.Fatal("gone.md is still in OpenViking")
	}

	if n := len(ov.calls(http.MethodPost, "/api/v1/content/batch-write")); n != 0 {
		t.Fatalf("batch-write used %d times", n)
	}
}

func TestConsumerMapsPrefixes(t *testing.T) {
	ctx := context.Background()
	mapFile := filepath.Join(t.TempDir(), "map.json")
	if err := os.WriteFile(mapFile, []byte(`{"JasperHG90/localstack": "viking://user/jasper/resources/projects/localstack"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	m, err := LoadMapping(mapFile)
	if err != nil {
		t.Fatal(err)
	}

	objects := map[string]string{
		"JasperHG90/localstack/docs/how-to/a.md":     "a",
		"JasperHG90/localstack/.okf/index.md":        "index",
		"JasperHG90/localstack/_state/manifest.json": "{}",
		"JasperHG90/other/docs/b.md":                 "b",
		"someone/localstack/docs/c.md":               "c",
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	c.Map = m
	for key := range objects {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatalf("%s: %v", key, err)
		}
	}

	want := map[string]bool{
		"viking://user/jasper/resources/projects/localstack/docs/how-to/a.md": true,
		"viking://user/jasper/resources/projects/localstack/.okf/index.md":    true,
	}
	got := map[string]bool{}
	for _, w := range ov.calls(http.MethodPost, "/api/v1/content/write") {
		got[fmt.Sprint(w.Body["uri"])] = true
	}
	if fmt.Sprint(got) != fmt.Sprint(want) {
		t.Fatalf("writes went to %v, want %v", got, want)
	}
	if n := len(ov.requests); n != 2 {
		t.Fatalf("want only the two writes to reach OpenViking, got %d requests: %+v", n, ov.requests)
	}
}

func setupStream(t *testing.T) (jetstream.JetStream, jetstream.Stream) {
	t.Helper()
	srv := natstest.Run(t)
	_, js := natstest.Connect(t, srv)
	s, err := stream.Ensure(context.Background(), js)
	if err != nil {
		t.Fatal(err)
	}
	return js, s
}

func publish(t *testing.T, js jetstream.JetStream, data []byte) {
	t.Helper()
	if _, err := js.Publish(context.Background(), stream.EventsSubject, data); err != nil {
		t.Fatal(err)
	}
}

// An error before any send, here the delivery record failing to answer, is
// retried by JetStream and dead-letters after MaxTries.
func TestConsumerRetriesThenDeadLetters(t *testing.T) {
	const broken = "JasperHG90/localstack/docs/broken.md"
	const flaky = "JasperHG90/localstack/docs/flaky.md"
	_, s3 := newFakeS3(t, map[string]string{broken: "x", flaky: "y"})
	ov, client := newFakeOV(t)
	js, s := setupStream(t)
	c := newConsumer(s3, client)
	c.MaxTries = 3
	rec := c.Record.(*memRecord)
	rec.failGets[broken] = -1
	rec.failGets[flaky] = 2
	runConsumer(t, c, js)

	publish(t, js, eventJSON("create", flaky))
	publish(t, js, eventJSON("create", broken))

	ctx := context.Background()
	var dead *jetstream.RawStreamMsg
	waitFor(t, "a dead letter", 10*time.Second, func() bool {
		m, err := s.GetLastMsgForSubject(ctx, stream.DeadSubject)
		dead = m
		return err == nil
	})
	if string(dead.Data) != string(eventJSON("create", broken)) {
		t.Fatalf("dead letter holds %s", dead.Data)
	}
	if dead.Header.Get(errorHeader) == "" {
		t.Fatal("dead letter carries no error")
	}

	cons, err := s.Consumer(ctx, durable)
	if err != nil {
		t.Fatal(err)
	}
	waitFor(t, "both events settled", 5*time.Second, func() bool {
		info, err := cons.Info(ctx)
		return err == nil && info.AckFloor.Stream == 2 && info.NumAckPending == 0 && info.NumPending == 0
	})
	// Long enough for several more backoffs, had the retries no bound.
	time.Sleep(500 * time.Millisecond)

	rec.mu.Lock()
	brokenTries, flakyTries := rec.gets[broken], rec.gets[flaky]
	rec.mu.Unlock()
	if brokenTries != c.MaxTries {
		t.Fatalf("broken.md: %d tries, want exactly %d", brokenTries, c.MaxTries)
	}
	// An ack before success would have stopped the retries at one try.
	if flakyTries != 3 {
		t.Fatalf("flaky.md: %d tries, want 3 (two failures, then success)", flakyTries)
	}
	if n := ov.writesTo(projRoot + "/docs/flaky.md"); n != 1 {
		t.Fatalf("flaky.md: %d writes, want 1", n)
	}
	if !ov.has(projRoot + "/docs/flaky.md") {
		t.Fatal("flaky.md never landed")
	}
	info, err := s.Info(ctx, jetstream.WithSubjectFilter(stream.DeadSubject))
	if err != nil {
		t.Fatal(err)
	}
	if n := info.State.Subjects[stream.DeadSubject]; n != 1 {
		t.Fatalf("want only broken.md dead-lettered, got %d dead letters", n)
	}
}

func TestConsumerPoolBound(t *testing.T) {
	const burst = 200
	objects := map[string]string{}
	for i := range burst {
		objects[fmt.Sprintf("JasperHG90/localstack/docs/f%03d.md", i)] = fmt.Sprint(i)
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	ov.writeDelay = 10 * time.Millisecond
	// Files with no object give the catch-up pass deletes and listings to
	// send alongside its writes.
	for i := range 40 {
		ov.seed(fmt.Sprintf("%s/old/d%02d/s.md", projRoot, i))
	}
	js, _ := setupStream(t)
	for key := range objects {
		publish(t, js, eventJSON("create", key))
	}

	c := newConsumer(s3, client)
	runConsumer(t, c, js)

	// Catch-up passes run beside the workers, as main runs them.
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan struct{})
	go func() {
		defer close(done)
		for ctx.Err() == nil {
			_ = c.CatchUp(ctx)
		}
	}()
	t.Cleanup(func() { cancel(); <-done })

	waitFor(t, "every write", 30*time.Second, func() bool {
		return len(ov.calls(http.MethodPost, "/api/v1/content/write")) >= burst
	})
	waitFor(t, "catch-up deletes", 30*time.Second, func() bool {
		return len(ov.under(projRoot+"/old")) == 0
	})
	if peak := ov.peak(); peak > c.Pool {
		t.Fatalf("%d OpenViking requests in flight, pool is %d", peak, c.Pool)
	}
	t.Logf("peak in flight: %d of %d", ov.peak(), c.Pool)
}

func TestConsumerFolderDeleteGuard(t *testing.T) {
	ctx := context.Background()
	_, s3 := newFakeS3(t, map[string]string{"JasperHG90/localstack/docs/c/e.md": "e"})
	ov, client := newFakeOV(t)
	docs := projRoot + "/docs"
	ov.seed(docs+"/a/b.md", docs+"/c/d.md", docs+"/c/e.md")
	c := newConsumer(s3, client)

	// docs/a holds only its summaries once b.md goes, so it is removed. docs
	// still holds c/, so it stays.
	if err := c.HandleEvent(ctx, eventJSON("delete", "JasperHG90/localstack/docs/a/b.md")); err != nil {
		t.Fatal(err)
	}
	if left := ov.under(docs + "/a"); len(left) != 0 {
		t.Fatalf("emptied folder docs/a still holds %v", left)
	}
	if !ov.has(docs) {
		t.Fatal("docs was removed while it still held c/")
	}

	// docs/c still holds e.md, so no recursive delete reaches it.
	if err := c.HandleEvent(ctx, eventJSON("delete", "JasperHG90/localstack/docs/c/d.md")); err != nil {
		t.Fatal(err)
	}
	if !ov.has(docs+"/c") || !ov.has(docs+"/c/e.md") {
		t.Fatal("docs/c or its remaining file was removed")
	}

	for _, d := range ov.calls(http.MethodDelete, "/api/v1/fs") {
		if d.Query.Get("recursive") == "true" && d.Query.Get("uri") != docs+"/a" {
			t.Errorf("recursive delete of %s", d.Query.Get("uri"))
		}
	}
	if len(ov.violations) != 0 {
		t.Fatalf("recursive delete of a folder with other entries: %v", ov.violations)
	}
	if n := len(ov.calls(http.MethodGet, "/api/v1/fs/stat")); n != 0 {
		t.Fatalf("fs/stat called %d times", n)
	}

	// A delete that answers 200 but leaves the folder is caught by ls.
	ov.seed(docs + "/x/y.md")
	ov.keepFolders = true
	if err := c.HandleEvent(ctx, eventJSON("delete", "JasperHG90/localstack/docs/x/y.md")); err == nil {
		t.Fatal("a folder still listed after its delete was reported as removed")
	}
}

func TestCatchUpRepairs(t *testing.T) {
	ctx := context.Background()
	_, s3 := newFakeS3(t, map[string]string{
		"JasperHG90/localstack/docs/new.md":          "# new\n",
		"JasperHG90/localstack/docs/kept.md":         "# kept\n",
		"JasperHG90/localstack/_state/manifest.json": "{}",
	})
	ov, client := newFakeOV(t)
	docs := projRoot + "/docs"
	ov.seed(docs+"/kept.md", docs+"/gone.md", docs+"/old/x.md")
	c := newConsumer(s3, client)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if got := ov.content(docs + "/new.md"); got != "# new\n" {
		t.Fatalf("new.md in OpenViking holds %q", got)
	}
	for _, u := range []string{docs + "/gone.md", docs + "/old/x.md"} {
		if ov.has(u) {
			t.Errorf("%s survived the catch-up pass", u)
		}
	}
	if left := ov.under(docs + "/old"); len(left) != 0 {
		t.Errorf("docs/old still holds %v", left)
	}
	if !ov.has(docs + "/kept.md") {
		t.Fatal("kept.md was removed")
	}
	if n := ov.writesTo(docs + "/kept.md"); n != 0 {
		t.Fatalf("kept.md rewritten %d times", n)
	}
	if ov.has(projRoot + "/_state/manifest.json") {
		t.Fatal("a _state/ key reached OpenViking")
	}
}

// OpenViking caps a recursive ls at 1000 entries and three levels, so the
// pass must see every file in a wide folder and a deep one, or it rewrites
// what is already there.
func TestCatchUpListsWholeTree(t *testing.T) {
	ctx := context.Background()
	objects := map[string]string{"JasperHG90/localstack/docs/a/b/c/d/deep.md": "deep"}
	uris := []string{projRoot + "/docs/a/b/c/d/deep.md"}
	for i := range 1200 {
		objects[fmt.Sprintf("JasperHG90/localstack/docs/wide/f%04d.md", i)] = "w"
		uris = append(uris, fmt.Sprintf("%s/docs/wide/f%04d.md", projRoot, i))
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	ov.seed(uris...)
	c := newConsumer(s3, client)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/content/write")); n != 0 {
		t.Fatalf("catch-up rewrote %d files OpenViking already holds", n)
	}
	if n := len(ov.calls(http.MethodDelete, "/api/v1/fs")); n != 0 {
		t.Fatalf("catch-up sent %d deletes", n)
	}
}

func TestApplySerializesPerKey(t *testing.T) {
	ctx := context.Background()
	const key = "JasperHG90/localstack/docs/a.md"
	const uri = projRoot + "/docs/a.md"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: "v1"})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	// A has read v1 and its write is held back until released.
	held, release := make(chan struct{}), make(chan struct{})
	ov.beforeWrite = func(_, content string) {
		if content == "v1" {
			close(held)
			<-release
		}
	}
	aDone := make(chan error, 1)
	go func() { aDone <- c.Apply(ctx, key) }()
	<-held

	bucketFake.set(key, "v2")
	bDone := make(chan error, 1)
	go func() { bDone <- c.Apply(ctx, key) }()
	// Without per-key ordering B reads and writes v2 now. With it, B waits
	// for A, and the timeout lets A go.
	var bErr error
	bFinished := false
	select {
	case bErr = <-bDone:
		bFinished = true
	case <-time.After(300 * time.Millisecond):
	}
	close(release)
	if err := <-aDone; err != nil {
		t.Fatalf("A: %v", err)
	}
	if !bFinished {
		bErr = <-bDone
	}
	if bErr != nil {
		t.Fatalf("B: %v", bErr)
	}
	if got := ov.content(uri); got != "v2" {
		t.Fatalf("OpenViking holds %q, want the latest content v2", got)
	}
}

func TestPerKeyLockNoDeadlock(t *testing.T) {
	var keys []string
	for _, dir := range []string{"a", "a/x", "b", "c/y/z"} {
		for i := range 3 {
			keys = append(keys, fmt.Sprintf("JasperHG90/localstack/%s/f%d.md", dir, i))
		}
	}
	objects := map[string]string{}
	for _, k := range keys {
		objects[k] = "seed"
	}
	bucketFake, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	ov.writeDelay = time.Millisecond
	c := newConsumer(s3, client)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	catchUpDone := make(chan struct{})
	go func() {
		defer close(catchUpDone)
		for ctx.Err() == nil {
			_ = c.CatchUp(ctx)
		}
	}()

	var wg sync.WaitGroup
	for w := range 8 {
		wg.Go(func() {
			r := rand.New(rand.NewPCG(uint64(w), 0))
			for i := range 40 {
				k := keys[r.IntN(len(keys))]
				batch := []string{k}
				switch r.IntN(3) {
				case 0:
					bucketFake.set(k, fmt.Sprintf("w%d-%d", w, i))
				case 1:
					bucketFake.del(k)
				case 2:
					// Empty k's folder so its removal reaches the tree lock.
					dir := k[:strings.LastIndex(k, "/")+1]
					batch = nil
					for _, other := range keys {
						if strings.HasPrefix(other, dir) && !strings.Contains(other[len(dir):], "/") {
							bucketFake.del(other)
							batch = append(batch, other)
						}
					}
				}
				for _, b := range batch {
					if err := c.Apply(ctx, b); err != nil {
						t.Errorf("apply %s: %v", b, err)
					}
				}
			}
		})
	}
	burstDone := make(chan struct{})
	go func() { wg.Wait(); close(burstDone) }()
	select {
	case <-burstDone:
	case <-time.After(60 * time.Second):
		t.Fatal("burst of writes, deletes and folder removals did not finish: deadlock")
	}
	cancel()
	<-catchUpDone

	for _, k := range keys {
		if err := c.Apply(context.Background(), k); err != nil {
			t.Fatalf("apply %s: %v", k, err)
		}
	}
	for _, k := range keys {
		uri, _, _ := c.Map.Resolve(k)
		bucketFake.mu.Lock()
		want, exists := bucketFake.objects[k]
		bucketFake.mu.Unlock()
		if exists && ov.content(uri) != want {
			t.Errorf("%s: OpenViking holds %q, bucket %q", uri, ov.content(uri), want)
		}
		if !exists && ov.has(uri) {
			t.Errorf("%s is in OpenViking but not in the bucket", uri)
		}
	}
	if n := len(c.keys.m); n != 0 {
		t.Errorf("%d key locks left after every holder finished", n)
	}
}

func TestLockConflictLogsBusy(t *testing.T) {
	const key = "JasperHG90/localstack/docs/busy.md"
	_, s3 := newFakeS3(t, map[string]string{key: "x"})
	ov, client := newFakeOV(t)
	ov.failWrites[projRoot+"/docs/busy.md"] = 1
	ov.failStatus, ov.failMessage = http.StatusConflict, lockTimeout
	js, s := setupStream(t)
	c := newConsumer(s3, client)
	clk := newFakeClock()
	c.Now = clk.now
	logs := captureLog(c)
	runConsumer(t, c, js)

	ctx := context.Background()
	publish(t, js, eventJSON("create", key))
	waitFor(t, "the event acked", 10*time.Second, func() bool {
		cons, err := s.Consumer(ctx, durable)
		if err != nil {
			return false
		}
		info, err := cons.Info(ctx)
		return err == nil && info.AckFloor.Stream == 1 && info.NumAckPending == 0
	})
	wantPending(t, c, key, "x", 1, clk.now().Add(15*time.Minute))
	clk.advance(15 * time.Minute)
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if !ov.has(projRoot + "/docs/busy.md") {
		t.Fatal("busy.md did not land once due")
	}
	if n := ov.writesTo(projRoot + "/docs/busy.md"); n != 2 {
		t.Fatalf("%d write attempts, want 2 (busy, then success once due)", n)
	}
	busy := logs.lines("folder busy")
	if len(busy) != 1 {
		t.Fatalf("want 1 folder busy line, got %q", busy)
	}
	if !strings.Contains(busy[0], "level=INFO") || !strings.Contains(busy[0], projRoot+"/docs/busy.md") {
		t.Fatalf("folder busy line is not INFO with the uri: %s", busy[0])
	}
	if warn := logs.lines("level=WARN"); len(warn) != 0 {
		t.Fatalf("a lock conflict logged at WARN: %q", warn)
	}
}

func TestOtherConflictFails(t *testing.T) {
	t.Run("other 409 warns", func(t *testing.T) {
		const key = "JasperHG90/localstack/docs/other.md"
		_, s3 := newFakeS3(t, map[string]string{key: "x"})
		ov, client := newFakeOV(t)
		ov.failWrites[projRoot+"/docs/other.md"] = 1
		ov.failStatus, ov.failMessage = http.StatusConflict, "resource already exists"
		js, _ := setupStream(t)
		c := newConsumer(s3, client)
		logs := captureLog(c)
		runConsumer(t, c, js)

		publish(t, js, eventJSON("create", key))
		waitFor(t, "other.md recorded pending", 10*time.Second, func() bool {
			got, _ := c.Record.(*memRecord).get(key)
			return got.Outcome == outcomePending
		})
		warn := logs.lines("send failed")
		if len(warn) != 1 || !strings.Contains(warn[0], "level=WARN") || len(logs.lines("folder busy")) != 0 {
			t.Fatalf("want one WARN send failed line and no folder busy line, got %q", logs.lines("msg="))
		}
	})
}

func TestCatchUpLockConflictIsBusy(t *testing.T) {
	_, s3 := newFakeS3(t, map[string]string{"JasperHG90/localstack/docs/keep.md": "keep"})
	ov, client := newFakeOV(t)
	gone := projRoot + "/docs/gone.md"
	ov.seed(projRoot+"/docs/keep.md", gone)
	ov.busyDeletes[gone] = true
	c := newConsumer(s3, client)
	logs := captureLog(c)

	err := c.CatchUp(context.Background())
	if err != nil && strings.Contains(err.Error(), "lock acquire timed out") {
		t.Fatalf("catch-up failed the pass on a lock conflict: %v", err)
	}
	busy := logs.lines("folder busy")
	if len(busy) != 1 || !strings.Contains(busy[0], "level=INFO") || !strings.Contains(busy[0], gone) {
		t.Fatalf("want one INFO folder busy line naming %s, got %q", gone, busy)
	}
	if !ov.has(gone) {
		t.Fatal("the busy file was deleted anyway")
	}

	t.Run("a busy stale folder waits for the next pass", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{})
		ov, client := newFakeOV(t)
		lone := projRoot + "/docs"
		ov.seed(lone + "/old/gone.md")
		ov.busyDeletes[lone] = true
		c := newConsumer(s3, client)
		logs := captureLog(c)

		if err := c.CatchUp(context.Background()); err != nil {
			t.Fatalf("a busy folder failed the pass: %v", err)
		}
		if busy := logs.lines("folder busy"); len(busy) != 1 || !strings.Contains(busy[0], lone) {
			t.Fatalf("want one folder busy line naming %s, got %q", lone, busy)
		}
		ov.mu.Lock()
		delete(ov.busyDeletes, lone)
		ov.mu.Unlock()
		if err := c.CatchUp(context.Background()); err != nil {
			t.Fatal(err)
		}
		if len(ov.under(lone)) != 0 {
			t.Fatal("the stale folder survived the next pass")
		}
	})
}

// A PNG header is not valid UTF-8, which is what a JSON content/write damages.
const (
	pngV1 = "\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x01\x00\xff\xd8v1"
	pngV2 = "\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x02\x00\xfe\xc0v2"
)

// requestOrder names each request by its path, in the order they arrived.
func requestOrder(ov *fakeOV) []string {
	ov.mu.Lock()
	defer ov.mu.Unlock()
	var out []string
	for _, r := range ov.requests {
		out = append(out, r.Method+" "+r.Path)
	}
	return out
}

func TestImageUploaded(t *testing.T) {
	ctx := context.Background()
	const key = "JasperHG90/localstack/docs/ref/diagram.png"
	d := projRoot + "/docs/ref"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: pngV1, "JasperHG90/localstack/docs/ref/Photo.JPG": pngV2})
	ov, client := newFakeOV(t)
	ov.seed(d + "/notes.md")
	ov.seedAdd(d+"/other.png", pngV2)
	before := map[string]string{}
	for _, u := range ov.under(d) {
		before[u] = ov.content(u)
	}
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/content/write")); n != 0 {
		t.Fatalf("an image went through content/write %d times", n)
	}
	uploads := ov.calls(http.MethodPost, "/api/v1/resources/temp_upload")
	adds := ov.calls(http.MethodPost, "/api/v1/resources")
	if len(uploads) != 1 || string(uploads[0].File) != pngV1 || uploads[0].FileName != "diagram.png" {
		t.Fatalf("want one temp_upload of the exact bytes as diagram.png, got %+v", uploads)
	}
	if len(adds) != 1 || adds[0].Body["to"] != d+"/diagram.png" || adds[0].Body["source_name"] != "diagram.png" ||
		adds[0].Body["wait"] != true || adds[0].Body["temp_file_id"] == nil {
		t.Fatalf("want one add resource with to=D/diagram.png, source_name=diagram.png, wait=true, got %+v", adds)
	}
	order := requestOrder(ov)
	if order[len(order)-2] != "POST /api/v1/resources/temp_upload" || order[len(order)-1] != "POST /api/v1/resources" {
		t.Fatalf("want temp_upload then add resource last, got %v", order)
	}
	if got := ov.content(d + "/diagram.png/diagram.png"); got != pngV1 {
		t.Fatalf("D/diagram.png/diagram.png holds %q, want the PNG's exact bytes", got)
	}
	for u, v := range before {
		if strings.HasSuffix(u, "/.abstract.md") || strings.HasSuffix(u, "/.overview.md") {
			continue
		}
		if !ov.has(strings.TrimSuffix(u, "/")) || ov.content(u) != v {
			t.Errorf("sibling %s changed", u)
		}
	}

	t.Run("extension is case-insensitive", func(t *testing.T) {
		if err := c.HandleEvent(ctx, eventJSON("create", "JasperHG90/localstack/docs/ref/Photo.JPG")); err != nil {
			t.Fatal(err)
		}
		if got := ov.content(d + "/Photo.JPG/Photo.JPG"); got != pngV2 {
			t.Fatalf("Photo.JPG was not uploaded as an image: %q", got)
		}
	})

	t.Run("lock 409 on the add is busy", func(t *testing.T) {
		bucketFake.set(key, pngV2)
		ov.age(d+"/diagram.png", time.Hour)
		ov.failWrites[d+"/diagram.png"] = 1
		ov.failStatus, ov.failMessage = http.StatusConflict, lockTimeout
		if err := c.Apply(ctx, key); !errors.Is(err, errLockBusy) {
			t.Fatalf("want errLockBusy, got %v", err)
		}
	})
}

func TestImageReplacesOldCopies(t *testing.T) {
	ctx := context.Background()
	const key = "JasperHG90/localstack/docs/ref/diagram.png"
	d := projRoot + "/docs/ref"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: pngV1})
	ov, client := newFakeOV(t)
	// The damaged copy the old text write left, a plain file at D/name.
	ov.seed(d+"/diagram.png", d+"/notes.md")
	c := newConsumer(s3, client)

	if err := c.Apply(ctx, key); err != nil {
		t.Fatal(err)
	}
	if ov.isFile(d + "/diagram.png") {
		t.Fatal("the plain file at D/diagram.png is still there")
	}
	dels := ov.calls(http.MethodDelete, "/api/v1/fs")
	if len(dels) != 1 || dels[0].Query.Get("uri") != d+"/diagram.png" || dels[0].Query.Get("recursive") == "true" {
		t.Fatalf("want one non-recursive delete of D/diagram.png, got %+v", dels)
	}
	if got := ov.content(d + "/diagram.png/diagram.png"); got != pngV1 {
		t.Fatalf("D/diagram.png/diagram.png holds %q", got)
	}

	bucketFake.set(key, pngV2)
	if err := c.Apply(ctx, key); err != nil {
		t.Fatal(err)
	}
	if got := ov.content(d + "/diagram.png/diagram.png"); got != pngV2 {
		t.Fatalf("D/diagram.png/diagram.png holds %q, want the changed PNG", got)
	}
	if n := len(ov.calls(http.MethodDelete, "/api/v1/fs")); n != 1 {
		t.Fatalf("the re-upload sent %d more deletes; the image folder must not be deleted", n-1)
	}
	want := []string{d + "/diagram.png/", d + "/diagram.png/.abstract.md", d + "/diagram.png/.overview.md", d + "/diagram.png/diagram.png"}
	var got []string
	for _, u := range ov.under(d) {
		if strings.HasPrefix(u, d+"/diagram.png") {
			got = append(got, u)
		}
	}
	if fmt.Sprint(got) != fmt.Sprint(want) {
		t.Fatalf("D holds %v for diagram.png, want %v", got, want)
	}
}

func TestNonUTF8TextSkipped(t *testing.T) {
	ctx := context.Background()
	const key = "JasperHG90/localstack/docs/latin1.txt"
	_, s3 := newFakeS3(t, map[string]string{key: "caf\xe9 au lait"})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	logs := captureLog(c)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	if reqs := requestOrder(ov); len(reqs) != 0 {
		t.Fatalf("a text file that is not UTF-8 reached OpenViking: %v", reqs)
	}
	lines := logs.lines("binary file skipped")
	if len(lines) != 1 || !strings.Contains(lines[0], "level=INFO") || !strings.Contains(lines[0], key) {
		t.Fatalf("want one INFO binary file skipped line naming %s, got %q", key, lines)
	}
}

func TestUTF8ObjectWrittenExactly(t *testing.T) {
	ctx := context.Background()
	const key = "JasperHG90/localstack/docs/naïve.md"
	const body = "# Café — 日本語 🚀\n\tß ∑ €\n"
	_, s3 := newFakeS3(t, map[string]string{key: body})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/resources/temp_upload")) + len(ov.calls(http.MethodPost, "/api/v1/resources")); n != 0 {
		t.Fatalf("a text file was uploaded as a resource %d times", n)
	}
	writes := ov.calls(http.MethodPost, "/api/v1/content/write")
	if len(writes) != 1 || writes[0].Body["content"] != body {
		t.Fatalf("want one content/write of the exact text, got %+v", writes)
	}
	if got := ov.content(projRoot + "/docs/naïve.md"); got != body {
		t.Fatalf("OpenViking holds %q, want %q", got, body)
	}
}

func TestCatchUpImages(t *testing.T) {
	ctx := context.Background()
	img := "JasperHG90/localstack/docs/img/"
	d := projRoot + "/docs/img"
	_, s3 := newFakeS3(t, map[string]string{
		img + "present.png": pngV1,
		img + "missing.png": pngV2,
		img + "migrate.png": pngV1,
		img + "keep.md":     "keep",
	})
	ov, client := newFakeOV(t)
	ov.seed(d + "/keep.md")
	ov.seedAdd(d+"/present.png", pngV1)
	ov.seedAdd(d+"/gone.png", pngV2)
	// The old plain copy, while its image is wanted but not uploaded yet.
	ov.seed(d + "/migrate.png")
	c := newConsumer(s3, client)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("catch-up failed: %v", err)
	}
	for _, a := range ov.calls(http.MethodPost, "/api/v1/resources") {
		if a.Body["to"] == d+"/present.png" {
			t.Fatal("catch-up re-uploaded an image OpenViking already holds")
		}
	}
	if got := ov.content(d + "/missing.png/missing.png"); got != pngV2 {
		t.Fatalf("the missing image was not uploaded: %q", got)
	}
	if got := ov.content(d + "/migrate.png/migrate.png"); got != pngV1 {
		t.Fatalf("migrate.png's image was removed or never uploaded: %q", got)
	}
	if ov.isFile(d + "/migrate.png") {
		t.Fatal("the old plain copy of migrate.png is still there")
	}
	for _, del := range ov.calls(http.MethodDelete, "/api/v1/fs") {
		if u := del.Query.Get("uri"); strings.HasPrefix(u, d+"/migrate.png") && del.Query.Get("recursive") == "true" ||
			strings.HasPrefix(u, d+"/present.png") || strings.HasPrefix(u, d+"/missing.png") {
			t.Errorf("catch-up deleted %s (recursive=%s)", u, del.Query.Get("recursive"))
		}
	}
	if p := ov.payload(d + "/gone.png"); len(p) != 0 {
		t.Fatalf("the image whose object is gone left %v", p)
	}
	// The emptied folder stays listed in D, as on the real server, so D
	// stays too. Neither fails the pass.
	if !ov.has(d) || !ov.has(d+"/keep.md") {
		t.Fatal("D or keep.md was removed")
	}

	writes := len(ov.calls(http.MethodPost, "/api/v1/content/write"))
	adds := len(ov.calls(http.MethodPost, "/api/v1/resources"))
	dels := len(ov.calls(http.MethodDelete, "/api/v1/fs"))
	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("second pass failed: %v", err)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/content/write")) - writes; n != 0 {
		t.Errorf("second pass wrote %d files", n)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/resources")) - adds; n != 0 {
		t.Errorf("second pass uploaded %d images", n)
	}
	if n := len(ov.calls(http.MethodDelete, "/api/v1/fs")) - dels; n != 0 {
		t.Errorf("second pass sent %d deletes", n)
	}
}

const (
	prefix  = "JasperHG90/localstack/"
	pdfBody = "%PDF-1.7\n\xff\xfe\x00\x01 binary"
	bigPNG  = "\x89PNG\r\n\x1a\n" + bigImage + " 5000x600"
)

func TestCatchUpSteadyState(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	_, s3 := newFakeS3(t, map[string]string{
		prefix + "docs/guide.md":            "# guide\n",
		prefix + "docs/img/small.png":       pngV1,
		prefix + "docs/img/big.png":         bigPNG,
		prefix + "docs/manual.pdf":          pdfBody,
		prefix + "docs/bundle.zip":          "PK\x03\x04 zip",
		prefix + "docs/page.html":           "<html>page</html>",
		prefix + "docs/data.csv":            "a,b\n1,2\n",
		prefix + "docs/flow.drawio":         "<mxfile/>",
		prefix + "docs/blank.csv":           " \n\t\n",
		prefix + "docs/LICENSE":             "MIT",
		prefix + ".okf/index.md":            "# index\n",
		prefix + ".okf/decisions/0001-x.md": "# x\n",
		prefix + "docs/notes/plan.md":       "# plan\n",
		prefix + "docs/v1.2/changes.txt":    "changes\n",
	})
	ov, client := newFakeOV(t)
	rec := newMemRecord()
	c := newConsumer(s3, client)
	c.Record = rec

	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("first pass: %v", err)
	}
	for _, u := range []string{
		d + "/guide.md", d + "/img/small.png/small.png", d + "/img/big.png/big_preview.jpg",
		d + "/img/big.png/tiles/big_1_3_1_1.png", d + "/manual.pdf/manual.md", d + "/bundle.zip/notes/data/data.md",
		d + "/page.html/page.md", d + "/data.csv/data.md", d + "/flow.drawio/flow.drawio.md", d + "/LICENSE/LICENSE.md",
		projRoot + "/.okf/index.md", projRoot + "/.okf/decisions/0001-x.md", d + "/notes/plan.md", d + "/v1.2/changes.txt",
	} {
		if !ov.isFile(u) {
			t.Errorf("the first pass left %s missing", u)
		}
	}
	for _, ch := range ov.changes() {
		if strings.Contains(ch, "blank.csv") {
			t.Errorf("a blank file reached OpenViking: %s", ch)
		}
	}
	tree := ov.under(projRoot)
	first := len(ov.changes())

	for pass := 2; pass <= 3; pass++ {
		if pass == 3 {
			// A restart keeps the record, which lives in NATS.
			c = newConsumer(s3, client)
			c.Record = rec
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatalf("pass %d: %v", pass, err)
		}
	}
	if extra := ov.changes()[first:]; len(extra) != 0 {
		t.Fatalf("passes 2 and 3 over an unchanged bucket changed OpenViking: %v", extra)
	}
	if after := ov.under(projRoot); fmt.Sprint(after) != fmt.Sprint(tree) {
		t.Fatalf("passes 2 and 3 changed the tree:\nbefore %v\nafter  %v", tree, after)
	}
}

func TestRoutesByType(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	text := map[string]string{
		"a.md": "# a\n", "b.txt": "b", "c.json": "{}", "d.yaml": "d: 1", "e.yml": "e: 1",
		"f.toml": "f = 1", "g.py": "print()", "h.js": "x()", "i.ts": "y()", "J.MD": "# J\n",
	}
	upload := map[string]string{
		"report.pdf": pdfBody, "page.html": "<p>x</p>", "data.csv": "a,b", "flow.drawio": "<mxfile/>",
		"run.sh": "#!/bin/sh\necho", "icon.svg": "<svg/>", "doc.docx": "PK docx", "bundle.zip": "PK zip",
		"pic.png": pngV1, "LICENSE": "MIT", ".gitignore": "*.pyc\n",
	}
	objects := map[string]string{}
	for name, body := range text {
		objects[prefix+"docs/"+name] = body
	}
	for name, body := range upload {
		objects[prefix+"docs/"+name] = body
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	for key := range objects {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatalf("%s: %v", key, err)
		}
	}
	for name, body := range text {
		writes := 0
		for _, w := range ov.calls(http.MethodPost, "/api/v1/content/write") {
			if w.Body["uri"] == d+"/"+name {
				writes++
				if w.Body["content"] != body {
					t.Errorf("%s written as %q", name, w.Body["content"])
				}
			}
		}
		if writes != 1 || ov.addsTo(d+"/"+name) != 0 {
			t.Errorf("%s: %d writes and %d adds, want one write", name, writes, ov.addsTo(d+"/"+name))
		}
	}
	for name, body := range upload {
		if n := ov.writesTo(d + "/" + name); n != 0 {
			t.Errorf("%s went through content/write %d times", name, n)
		}
		var temps []ovRequest
		for _, u := range ov.calls(http.MethodPost, "/api/v1/resources/temp_upload") {
			if u.FileName == name {
				temps = append(temps, u)
			}
		}
		if len(temps) != 1 || string(temps[0].File) != body {
			t.Errorf("%s: want one temp_upload of its exact bytes, got %d", name, len(temps))
		}
		var adds []ovRequest
		for _, a := range ov.calls(http.MethodPost, "/api/v1/resources") {
			if a.Body["to"] == d+"/"+name {
				adds = append(adds, a)
			}
		}
		if len(adds) != 1 || adds[0].Body["source_name"] != name || adds[0].Body["wait"] != true {
			t.Errorf("%s: want one add with to=D/%s, source_name=%s, wait=true, got %+v", name, name, name, adds)
		}
	}
}

func TestBlankObjectSkipped(t *testing.T) {
	ctx := context.Background()
	objects := map[string]string{
		prefix + "docs/empty.pdf":  "",
		prefix + "docs/space.csv":  " \n\t ",
		prefix + "docs/blank.md":   "\n\n",
		prefix + "docs/img/no.png": "",
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	logs := captureLog(c)

	for key := range objects {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatalf("%s: %v", key, err)
		}
	}
	if reqs := requestOrder(ov); len(reqs) != 0 {
		t.Fatalf("a blank object reached OpenViking: %v", reqs)
	}
	lines := logs.lines("blank file skipped")
	if len(lines) != len(objects) {
		t.Fatalf("want %d blank file skipped lines, got %q", len(objects), lines)
	}
	for _, line := range lines {
		if !strings.Contains(line, "level=INFO") {
			t.Fatalf("blank file skipped is not INFO: %s", line)
		}
	}
	for range 2 {
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if ch := ov.changes(); len(ch) != 0 {
		t.Fatalf("catch-up sent blank objects: %v", ch)
	}
}

func TestOSJunkFiltered(t *testing.T) {
	ctx := context.Background()
	nul := strings.Repeat("\x00", 64) + "Bud1"
	junk := map[string]string{
		".DS_Store":                             nul,
		"docs/.DS_Store":                        nul,
		"docs/._guide.md":                       "\x00\x05\x16\x07 AppleDouble",
		"docs/Thumbs.db":                        nul,
		"docs/desktop.ini":                      "[.ShellClassInfo]",
		"docs/__pycache__/x.cpython-312.pyc":    "\x00 pyc",
		"scripts/.pytest_cache/v/cache/nodeids": "[]",
		".mypy_cache/3.12/x.json":               "{}",
		".ruff_cache/0.1/x":                     "cache",
		"web/node_modules/left-pad/index.js":    "x()",
		".venv/lib/site.py":                     "print()",
		".git/config":                           "[core]",
		"docs/a.pyc":                            "\x00 pyc",
		"docs/b.pyo":                            "\x00 pyo",
		".claude/settings.json":                 "{}",
		"docs/.claude/agents/x.md":              "# agent",
		".terraform/providers/lock.json":        "{}",
		"infra/.terraform/terraform.tfstate":    "{}",
		"logs/run.jsonl":                        "{\"a\":1}\n",
		"docs/trace.JSONL":                      "{}\n",
		"notes/app.log":                         "started\n",
	}
	objects := map[string]string{prefix + "docs/guide.md": "# guide\n"}
	for k, v := range junk {
		objects[prefix+k] = v
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	for k := range junk {
		if err := c.HandleEvent(ctx, eventJSON("create", prefix+k)); err != nil {
			t.Fatalf("%s: %v", k, err)
		}
	}
	if reqs := requestOrder(ov); len(reqs) != 0 {
		t.Fatalf("junk reached OpenViking: %v", reqs)
	}

	// Copies an older consumer sent.
	ov.seed(projRoot+"/docs/guide.md", projRoot+"/docs/._guide.md", projRoot+"/.git/config",
		projRoot+"/docs/__pycache__/x.cpython-312.pyc", projRoot+"/.venv/lib/site.py", projRoot+"/docs/a.pyc")
	ov.seedAdd(projRoot+"/docs/.DS_Store", nul)
	ov.seed(projRoot+"/.claude/settings.json", projRoot+"/docs/.claude/agents/x.md", projRoot+"/infra/.terraform/terraform.tfstate")
	ov.seedAdd(projRoot+"/logs/run.jsonl", "{}")
	ov.seedAdd(projRoot+"/notes/app.log", "started")
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	for _, u := range []string{"/docs/._guide.md", "/.git", "/docs/__pycache__", "/.venv", "/docs/a.pyc", "/docs/.DS_Store",
		"/.claude", "/docs/.claude", "/infra/.terraform", "/logs/run.jsonl", "/notes/app.log"} {
		if ov.isFile(projRoot+u) || len(ov.payload(projRoot+u)) != 0 {
			t.Errorf("the junk copy %s survived a pass", u)
		}
	}
	if !ov.isFile(projRoot + "/docs/guide.md") {
		t.Fatal("guide.md was removed")
	}
	before := len(ov.changes())
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if extra := ov.changes()[before:]; len(extra) != 0 {
		t.Fatalf("the second pass changed OpenViking: %v", extra)
	}
	for _, ch := range ov.changes() {
		if strings.HasPrefix(ch, "write") || strings.HasPrefix(ch, "add") || strings.HasPrefix(ch, "temp_upload") {
			t.Errorf("junk sent: %s", ch)
		}
	}
}

func TestRecordedVersionNotResent(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"

	t.Run("delivered", func(t *testing.T) {
		const key, text = prefix + "docs/r.pdf", prefix + "docs/t.md"
		bucketFake, s3 := newFakeS3(t, map[string]string{key: pdfBody, text: "# t\n"})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		for range 2 {
			for _, k := range []string{key, text} {
				if err := c.HandleEvent(ctx, eventJSON("create", k)); err != nil {
					t.Fatal(err)
				}
			}
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if a, w := ov.addsTo(d+"/r.pdf"), ov.writesTo(d+"/t.md"); a != 1 || w != 1 {
			t.Fatalf("one version sent %d adds and %d writes, want one each", a, w)
		}
		bucketFake.set(key, pdfBody+" v2")
		for range 2 {
			if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
				t.Fatal(err)
			}
		}
		if n := ov.addsTo(d + "/r.pdf"); n != 2 {
			t.Fatalf("a new version: %d adds in all, want 2", n)
		}
	})

	t.Run("refused", func(t *testing.T) {
		const key = prefix + "docs/x.pdf"
		bucketFake, s3 := newFakeS3(t, map[string]string{key: pdfBody})
		ov, client := newFakeOV(t)
		ov.failWrites[d+"/x.pdf"] = -1
		ov.failStatus, ov.failMessage = http.StatusBadRequest, "INVALID_ARGUMENT: unsupported"
		c := newConsumer(s3, client)
		for range 2 {
			if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
				t.Fatalf("a refusal was not acked: %v", err)
			}
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if n := ov.addsTo(d + "/x.pdf"); n != 1 {
			t.Fatalf("a refused version: %d adds, want 1", n)
		}
		if got, _ := c.Record.(*memRecord).get(key); got != (Delivery{ETag: etag(pdfBody), Outcome: outcomeRefused}) {
			t.Fatalf("record holds %+v", got)
		}
		bucketFake.set(key, pdfBody+" v2")
		for range 2 {
			if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
				t.Fatal(err)
			}
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if n := ov.addsTo(d + "/x.pdf"); n != 2 {
			t.Fatalf("a new version after a refusal: %d adds in all, want 2", n)
		}
	})

	t.Run("failed", func(t *testing.T) {
		const key = prefix + "docs/f.pdf"
		_, s3 := newFakeS3(t, map[string]string{key: pdfBody})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		c.Record.(*memRecord).set(key, Delivery{ETag: etag(pdfBody), Outcome: outcomeFailed, Failures: 5})
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatal(err)
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if n := ov.addsTo(d + "/f.pdf"); n != 0 {
			t.Fatalf("a failed version: %d adds, want 0", n)
		}
	})
}

func TestFirstPassSeedsRecord(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	objects := map[string]string{
		prefix + "docs/a.md":       "# a\n",
		prefix + "docs/img/x.png":  pngV1,
		prefix + "docs/manual.pdf": pdfBody,
	}
	bucketFake, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	ov.seed(d+"/a.md", d+"/stale.md")
	ov.seedAdd(d+"/img/x.png", pngV1)
	ov.seedAdd(d+"/manual.pdf", pdfBody)
	// stale.md changed in the bucket after OpenViking got the old copy.
	ov.age(d+"/stale.md", time.Hour)
	bucketFake.set(prefix+"docs/stale.md", "# stale v2\n")
	rec := newMemRecord()
	c := newConsumer(s3, client)
	c.Record = rec

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if ch := ov.changes(); len(ch) != 0 {
		t.Fatalf("the first pass resubmitted what OpenViking holds: %v", ch)
	}
	for key, body := range objects {
		if got, _ := rec.get(key); got != (Delivery{ETag: etag(body), Outcome: outcomeDelivered, Location: projRoot + "/" + strings.TrimPrefix(key, prefix)}) {
			t.Errorf("%s: record holds %+v", key, got)
		}
	}
	if got, ok := rec.get(prefix + "docs/stale.md"); ok {
		t.Fatalf("a copy older than its object was recorded as delivered: %+v", got)
	}
	for key := range objects {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatal(err)
		}
	}
	if ch := ov.changes(); len(ch) != 0 {
		t.Fatalf("events for seeded versions were sent: %v", ch)
	}
	if err := c.HandleEvent(ctx, eventJSON("create", prefix+"docs/stale.md")); err != nil {
		t.Fatal(err)
	}
	if n := ov.writesTo(d + "/stale.md"); n != 1 {
		t.Fatalf("the changed file was written %d times, want 1", n)
	}
}

func TestUploadStreams(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/img/photo.png"
	var b strings.Builder
	b.WriteString(pngV1)
	for i := range 64 << 10 {
		b.WriteByte(byte(i*7 + 1))
	}
	body := b.String()
	bucketFake, s3 := newFakeS3(t, map[string]string{key: body})
	ov, client := newFakeOV(t)
	// S3 sends half the object, then waits for the upload to start. A
	// consumer that reads the whole object before it uploads waits out the
	// hold instead.
	bucketFake.holdKey, bucketFake.hold = key, make(chan struct{})
	var once sync.Once
	ov.onTempUpload = func() { once.Do(func() { close(bucketFake.hold) }) }
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	bucketFake.mu.Lock()
	timedOut := bucketFake.holdTimedOut
	bucketFake.mu.Unlock()
	if timedOut {
		t.Fatal("the upload started only after the whole object was read")
	}
	uploads := ov.calls(http.MethodPost, "/api/v1/resources/temp_upload")
	if len(uploads) != 1 || string(uploads[0].File) != body {
		t.Fatalf("want one temp_upload of the exact bytes, got %d", len(uploads))
	}
	if uploads[0].ContentLength <= int64(len(body)) {
		t.Fatalf("temp_upload sent Content-Length %d for a %d-byte file", uploads[0].ContentLength, len(body))
	}
}

func TestCatchUpGhostDeletedOnce(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	_, s3 := newFakeS3(t, map[string]string{prefix + "docs/keep.md": "keep"})
	ov, client := newFakeOV(t)
	ov.seed(d + "/keep.md")
	ov.seedAdd(d+"/gone.png", pngV1)
	ov.seedAdd(d+"/big.png", bigPNG)
	ov.seedAdd(d+"/old.pdf", pdfBody)
	if _, err := client.Delete(ctx, d+"/old.pdf", true); err != nil {
		t.Fatal(err)
	}
	c := newConsumer(s3, client)
	base := len(ov.changes())

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	got := ov.changes()[base:]
	want := []string{"delete " + d + "/big.png recursive=true", "delete " + d + "/gone.png recursive=true"}
	sort.Strings(got)
	if fmt.Sprint(got) != fmt.Sprint(want) {
		t.Fatalf("first pass sent %v, want %v", got, want)
	}
	for _, f := range []string{"/gone.png", "/big.png", "/old.pdf"} {
		if p := ov.payload(d + f); len(p) != 0 {
			t.Errorf("%s still holds %v", f, p)
		}
	}
	if !ov.has(d + "/big.png/tiles") {
		t.Fatal("the fake did not leave the tiled image's ghost")
	}
	mid := len(ov.changes())
	for range 2 {
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if extra := ov.changes()[mid:]; len(extra) != 0 {
		t.Fatalf("a ghost was deleted again: %v", extra)
	}
	if !ov.isFile(d + "/keep.md") {
		t.Fatal("keep.md was removed")
	}
}

func TestCatchUpFoldersJudgedByContents(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	wanted := []string{"docs/report.pdf/notes.md", ".okf/index.md", "docs/notes/plan.md", "docs/v1.2/changes.md"}
	objects := map[string]string{}
	for _, k := range wanted {
		objects[prefix+k] = "# " + k
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	for _, k := range wanted {
		ov.seed(projRoot + "/" + k)
	}
	ov.seed(d+"/old.pdf/old.md", d+"/archive/2019/x.md", d+"/archive/y.md", d+"/archive.v2/z.md")
	c := newConsumer(s3, client)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	got := ov.changes()
	sort.Strings(got)
	want := []string{
		"delete " + d + "/archive recursive=true",
		"delete " + d + "/archive.v2 recursive=true",
		"delete " + d + "/old.pdf recursive=true",
	}
	if fmt.Sprint(got) != fmt.Sprint(want) {
		t.Fatalf("first pass sent %v, want one recursive delete per stale folder %v", got, want)
	}
	for _, k := range wanted {
		if !ov.isFile(projRoot + "/" + k) {
			t.Errorf("%s was removed", k)
		}
	}
	for _, f := range []string{"/old.pdf", "/archive", "/archive.v2"} {
		if len(ov.under(d+f)) != 0 {
			t.Errorf("the stale folder %s survived a pass", f)
		}
	}
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if extra := ov.changes()[len(got):]; len(extra) != 0 {
		t.Fatalf("the second pass changed OpenViking: %v", extra)
	}
}

func TestTimedOutAddNotResent(t *testing.T) {
	if DefaultUploadTimeout < 10*time.Minute || DefaultUploadTimeout <= DefaultRequestTimeout {
		t.Fatalf("an upload waits %s, other requests %s", DefaultUploadTimeout, DefaultRequestTimeout)
	}
	ctx := context.Background()
	const key = prefix + "docs/slow.png"
	_, s3 := newFakeS3(t, map[string]string{key: pngV1})
	ov, client := newFakeOV(t)
	client.UploadTimeout = 300 * time.Millisecond
	ov.addDelay = time.Second
	js, s := setupStream(t)
	c := newConsumer(s3, client)
	runConsumer(t, c, js)

	publish(t, js, eventJSON("create", key))
	var cons jetstream.Consumer
	waitFor(t, "the event acked", 10*time.Second, func() bool {
		var err error
		if cons, err = s.Consumer(ctx, durable); err != nil {
			return false
		}
		info, err := cons.Info(ctx)
		return err == nil && info.AckFloor.Stream == 1 && info.NumAckPending == 0
	})
	time.Sleep(1500 * time.Millisecond)
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := ov.addsTo(projRoot + "/docs/slow.png"); n != 1 {
		t.Fatalf("an add the client gave up on was sent %d times", n)
	}
	info, err := cons.Info(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if info.Delivered.Consumer != 1 {
		t.Fatalf("the event was delivered %d times", info.Delivered.Consumer)
	}
	if _, err := s.GetLastMsgForSubject(ctx, stream.DeadSubject); err == nil {
		t.Fatal("the event was dead-lettered")
	}
}

func TestServerErrorWithFilesAccepted(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/blob.bin"
	nul := strings.Repeat("\x00", 64) + "Bud1"
	_, s3 := newFakeS3(t, map[string]string{key: nul})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	for range 2 {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatalf("a 500 that stored the file was not acked: %v", err)
		}
	}
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := ov.addsTo(projRoot + "/docs/blob.bin"); n != 1 {
		t.Fatalf("%d adds, want 1", n)
	}
	if p := ov.payload(projRoot + "/docs/blob.bin"); len(p) == 0 {
		t.Fatal("the fake stored nothing")
	}
	if got, _ := c.Record.(*memRecord).get(key); got.Outcome != outcomeDelivered {
		t.Fatalf("record holds %+v", got)
	}
}

func TestCatchUpRacesEvent(t *testing.T) {
	const key = prefix + "docs/new.png"
	for _, first := range []string{"event", "catch-up"} {
		t.Run(first+" first", func(t *testing.T) {
			ctx := context.Background()
			_, s3 := newFakeS3(t, map[string]string{key: pngV1})
			ov, client := newFakeOV(t)
			c := newConsumer(s3, client)
			held, release := make(chan struct{}), make(chan struct{})
			var once sync.Once
			ov.beforeAdd = func(string) { once.Do(func() { close(held); <-release }) }

			event := func() error { return c.HandleEvent(ctx, eventJSON("create", key)) }
			catchUp := func() error { return c.CatchUp(ctx) }
			a, b := event, catchUp
			if first == "catch-up" {
				a, b = catchUp, event
			}
			aDone, bDone := make(chan error, 1), make(chan error, 1)
			go func() { aDone <- a() }()
			select {
			case <-held:
			case <-time.After(5 * time.Second):
				t.Fatal("the first add never started")
			}
			go func() { bDone <- b() }()
			time.Sleep(300 * time.Millisecond)
			close(release)
			for _, done := range []chan error{aDone, bDone} {
				if err := <-done; err != nil {
					t.Fatal(err)
				}
			}
			if n := ov.addsTo(projRoot + "/docs/new.png"); n != 1 {
				t.Fatalf("one version was added %d times", n)
			}
		})
	}
}

func TestFailedUpdateRetried(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/d.png"
	folder := projRoot + "/docs/d.png"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: pngV1})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	ov.age(folder, time.Hour)
	bucketFake.set(key, pngV2)
	ov.failWrites[folder] = 1
	clk := newFakeClock()
	c.Now = clk.now
	if err := c.HandleEvent(ctx, eventJSON("create", key)); err == nil {
		t.Fatal("a failed update over the old version's files was acked")
	}
	clk.advance(15 * time.Minute)
	for range 2 {
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatal(err)
		}
	}
	if got := ov.content(folder + "/d.png"); got != pngV2 {
		t.Fatalf("OpenViking holds %q, want v2", got)
	}
	if n := ov.addsTo(folder); n != 3 {
		t.Fatalf("%d adds, want 3: v1, the failed v2, the retried v2", n)
	}
}

func TestSlowAddSendsInProgress(t *testing.T) {
	const key = prefix + "docs/slow.png"
	settle := func(t *testing.T, s jetstream.Stream, ov *fakeOV) {
		t.Helper()
		ctx := context.Background()
		var cons jetstream.Consumer
		waitFor(t, "the event acked", 15*time.Second, func() bool {
			var err error
			if cons, err = s.Consumer(ctx, durable); err != nil {
				return false
			}
			info, err := cons.Info(ctx)
			return err == nil && info.AckFloor.Stream == 1 && info.NumAckPending == 0
		})
		info, err := cons.Info(ctx)
		if err != nil {
			t.Fatal(err)
		}
		if info.Delivered.Consumer != 1 {
			t.Fatalf("the event was delivered %d times", info.Delivered.Consumer)
		}
		if n := ov.addsTo(projRoot + "/docs/slow.png"); n != 1 {
			t.Fatalf("%d adds, want 1", n)
		}
	}

	t.Run("slow add", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: pngV1})
		ov, client := newFakeOV(t)
		ov.addDelay = 2500 * time.Millisecond
		js, s := setupStream(t)
		c := newConsumer(s3, client)
		c.AckWait = time.Second
		runConsumer(t, c, js)
		publish(t, js, eventJSON("create", key))
		settle(t, s, ov)
	})

	t.Run("waiting on the key lock", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: pngV1})
		ov, client := newFakeOV(t)
		ov.addDelay = 2500 * time.Millisecond
		js, s := setupStream(t)
		c := newConsumer(s3, client)
		c.AckWait = time.Second
		catchUp := make(chan error, 1)
		go func() { catchUp <- c.CatchUp(context.Background()) }()
		waitFor(t, "catch-up's add", 5*time.Second, func() bool { return ov.addsTo(projRoot+"/docs/slow.png") == 1 })
		runConsumer(t, c, js)
		publish(t, js, eventJSON("create", key))
		settle(t, s, ov)
		if err := <-catchUp; err != nil {
			t.Fatal(err)
		}
	})
}

func TestEventDeletesUploadFolder(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	_, s3 := newFakeS3(t, map[string]string{})
	ov, client := newFakeOV(t)
	ov.seedAdd(d+"/big.png", bigPNG)
	ov.seedAdd(d+"/doc.pdf", pdfBody)
	c := newConsumer(s3, client)
	rec := c.Record.(*memRecord)
	for _, name := range []string{"big.png", "doc.pdf"} {
		_ = rec.Put(ctx, prefix+"docs/"+name, Delivery{ETag: "old", Outcome: outcomeDelivered})
	}

	for range 2 {
		for _, name := range []string{"big.png", "doc.pdf"} {
			if err := c.HandleEvent(ctx, eventJSON("delete", prefix+"docs/"+name)); err != nil {
				t.Fatalf("%s: %v", name, err)
			}
		}
	}
	got := ov.changes()
	sort.Strings(got)
	// docs holds no file once both go, so it goes too, and each stays a ghost.
	want := []string{"delete " + d + " recursive=true", "delete " + d + "/big.png recursive=true", "delete " + d + "/doc.pdf recursive=true"}
	if fmt.Sprint(got) != fmt.Sprint(want) {
		t.Fatalf("two delete events each sent %v, want one recursive delete per folder %v", got, want)
	}
	for _, name := range []string{"big.png", "doc.pdf"} {
		if p := ov.payload(d + "/" + name); len(p) != 0 {
			t.Errorf("%s still holds %v", name, p)
		}
		if _, ok := rec.get(prefix + "docs/" + name); ok {
			t.Errorf("%s is still in the delivery record", name)
		}
	}
}

func TestKVRecord(t *testing.T) {
	ctx := context.Background()
	srv := natstest.Run(t)
	_, js := natstest.Connect(t, srv)
	kv, err := stream.EnsureRecord(ctx, js)
	if err != nil {
		t.Fatal(err)
	}
	r := KVRecord{KV: kv}
	const key = prefix + "docs/naïve file (1).md"
	if _, ok, err := r.Get(ctx, key); ok || err != nil {
		t.Fatalf("empty record: ok=%v err=%v", ok, err)
	}
	want := Delivery{ETag: "abc", Outcome: outcomeRefused}
	if err := r.Put(ctx, key, want); err != nil {
		t.Fatal(err)
	}
	if got, ok, err := r.Get(ctx, key); !ok || err != nil || got != want {
		t.Fatalf("got %+v ok=%v err=%v", got, ok, err)
	}
	if keys, err := r.Keys(ctx); err != nil || fmt.Sprint(keys) != fmt.Sprint([]string{key}) {
		t.Fatalf("keys %v err=%v", keys, err)
	}
	if err := r.Delete(ctx, key); err != nil {
		t.Fatal(err)
	}
	if _, ok, err := r.Get(ctx, key); ok || err != nil {
		t.Fatalf("after delete: ok=%v err=%v", ok, err)
	}
	if keys, err := r.Keys(ctx); err != nil || len(keys) != 0 {
		t.Fatalf("keys after delete %v err=%v", keys, err)
	}
}

// ls gives times to the second, so v1's files and a v2 add that starts in
// the same second look alike. A failed v2 must still be retried.
func TestFailedUpdateSameSecond(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/s.png"
	folder := projRoot + "/docs/s.png"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: pngV1})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	time.Sleep(time.Until(time.Now().Truncate(time.Second).Add(time.Second)))
	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	bucketFake.set(key, pngV2)
	ov.failWrites[folder] = 1
	clk := newFakeClock()
	c.Now = clk.now
	if err := c.HandleEvent(ctx, eventJSON("create", key)); err == nil {
		t.Fatal("a failed update in the same second as the old files was acked")
	}
	clk.advance(15 * time.Minute)
	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	if got := ov.content(folder + "/s.png"); got != pngV2 {
		t.Fatalf("OpenViking holds %q, want v2", got)
	}
}

// A key deleted while its event was lost, then put back with the same bytes,
// is sent again: catch-up drops record entries for keys the bucket lacks.
func TestCatchUpPrunesRecord(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/p.pdf"
	folder := projRoot + "/docs/p.pdf"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: pdfBody, prefix + "docs/keep.md": "keep"})
	ov, client := newFakeOV(t)
	ov.seed(projRoot + "/docs/keep.md")
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	bucketFake.del(key)
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if _, ok := c.Record.(*memRecord).get(key); ok {
		t.Fatal("the record still holds a key the bucket lacks")
	}
	bucketFake.set(key, pdfBody)
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := ov.addsTo(folder); n != 2 {
		t.Fatalf("%d adds, want 2: the first, and the same bytes put back", n)
	}
	if p := ov.payload(folder); len(p) == 0 {
		t.Fatal("the key put back is not in OpenViking")
	}
}

// retryAfterFailure is the operator's backoff: how long after its 1st to 4th
// failed send a pending version may be sent again.
var retryAfterFailure = []time.Duration{15 * time.Minute, time.Hour, 6 * time.Hour, 24 * time.Hour}

// wantPending fails unless the record holds key's version body as pending
// after n failures, due at due.
func wantPending(t *testing.T, c *Consumer, key, body string, n int, due time.Time) {
	t.Helper()
	got, _ := c.Record.(*memRecord).get(key)
	want := Delivery{ETag: etag(body), Outcome: outcomePending, Failures: n, NotBefore: due}
	if !got.NotBefore.Equal(want.NotBefore) || got.ETag != want.ETag || got.Outcome != want.Outcome || got.Failures != want.Failures {
		t.Fatalf("record holds %+v, want %+v", got, want)
	}
}

func TestPendingVersionBacksOff(t *testing.T) {
	ctx := context.Background()
	const key, body = prefix + "docs/p.md", "# p\n"
	uri := projRoot + "/docs/p.md"

	t.Run("each retry waits its turn", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: body})
		ov, client := newFakeOV(t)
		ov.failWrites[uri] = -1
		c := newConsumer(s3, client)
		clk := newFakeClock()
		c.Now = clk.now

		_ = c.HandleEvent(ctx, eventJSON("create", key))
		if n := ov.writesTo(uri); n != 1 {
			t.Fatalf("the first event sent %d writes", n)
		}
		// Whichever path reaches the key once it is due sends it.
		by := []string{"catch-up", "event", "catch-up", "event"}
		for i, wait := range retryAfterFailure {
			wantPending(t, c, key, body, i+1, clk.now().Add(wait))
			clk.advance(wait - time.Second)
			_ = c.HandleEvent(ctx, eventJSON("create", key))
			if err := c.CatchUp(ctx); err != nil {
				t.Fatalf("catch-up failed the pass: %v", err)
			}
			if n := ov.writesTo(uri); n != i+1 {
				t.Fatalf("after failure %d, a send a second before it was due: %d writes", i+1, n)
			}
			clk.advance(time.Second)
			if by[i] == "event" {
				_ = c.HandleEvent(ctx, eventJSON("create", key))
			} else if err := c.CatchUp(ctx); err != nil {
				t.Fatalf("catch-up failed the pass: %v", err)
			}
			if n := ov.writesTo(uri); n != i+2 {
				t.Fatalf("after failure %d, the %s once due sent %d writes in all, want %d", i+1, by[i], n, i+2)
			}
		}
	})

	// The only retry for a failed update of a file OpenViking already holds,
	// once its event is acked: catch-up's seed sees the folder present but the
	// version pending, and resends it when due.
	t.Run("catch-up retries a failed update over an existing upload", func(t *testing.T) {
		const key = prefix + "docs/u.png"
		folder := projRoot + "/docs/u.png"
		bucketFake, s3 := newFakeS3(t, map[string]string{key: pngV1})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
			t.Fatal(err)
		}
		ov.age(folder, time.Hour)
		bucketFake.set(key, pngV2)
		ov.failWrites[folder] = 1
		clk := newFakeClock()
		c.Now = clk.now
		_ = c.HandleEvent(ctx, eventJSON("create", key))
		if n := ov.addsTo(folder); n != 2 {
			t.Fatalf("%d adds after the failed update, want 2", n)
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if n := ov.addsTo(folder); n != 2 {
			t.Fatalf("catch-up resent the update before it was due: %d adds", n)
		}
		clk.advance(15 * time.Minute)
		for range 2 {
			if err := c.CatchUp(ctx); err != nil {
				t.Fatal(err)
			}
		}
		if got := ov.content(folder + "/u.png"); got != pngV2 {
			t.Fatalf("OpenViking holds %q, want v2", got)
		}
		if n := ov.addsTo(folder); n != 3 {
			t.Fatalf("%d adds, want 3: v1, the failed v2, catch-up's retried v2", n)
		}
	})

	t.Run("a retry that lands is delivered", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: body})
		ov, client := newFakeOV(t)
		ov.failWrites[uri] = 1
		ov.failStatus, ov.failMessage = http.StatusConflict, lockTimeout
		c := newConsumer(s3, client)
		clk := newFakeClock()
		c.Now = clk.now

		_ = c.HandleEvent(ctx, eventJSON("create", key))
		wantPending(t, c, key, body, 1, clk.now().Add(15*time.Minute))
		clk.advance(15 * time.Minute)
		for range 2 {
			if err := c.CatchUp(ctx); err != nil {
				t.Fatal(err)
			}
		}
		if got, _ := c.Record.(*memRecord).get(key); got != (Delivery{ETag: etag(body), Outcome: outcomeDelivered, Location: uri}) {
			t.Fatalf("record holds %+v", got)
		}
		if n := ov.writesTo(uri); n != 2 {
			t.Fatalf("%d writes, want 2: the busy one and the retry", n)
		}
	})
}

func TestCatchUpRecordsOwnFailure(t *testing.T) {
	ctx := context.Background()
	cases := []struct {
		name, key, body, target string
		status                  int
		message                 string
		sends                   func(ov *fakeOV, target string) int
	}{
		{"5xx on a write", prefix + "docs/w.md", "# w\n", projRoot + "/docs/w.md",
			http.StatusInternalServerError, "write refused", (*fakeOV).writesTo},
		{"held lock on an add", prefix + "docs/a.pdf", pdfBody, projRoot + "/docs/a.pdf",
			http.StatusConflict, lockTimeout, (*fakeOV).addsTo},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, s3 := newFakeS3(t, map[string]string{tc.key: tc.body})
			ov, client := newFakeOV(t)
			ov.failWrites[tc.target] = -1
			ov.failStatus, ov.failMessage = tc.status, tc.message
			c := newConsumer(s3, client)
			clk := newFakeClock()
			c.Now = clk.now

			if err := c.CatchUp(ctx); err != nil {
				t.Fatalf("catch-up failed the pass on its own send: %v", err)
			}
			wantPending(t, c, tc.key, tc.body, 1, clk.now().Add(15*time.Minute))
			for range 2 {
				if err := c.CatchUp(ctx); err != nil {
					t.Fatal(err)
				}
				clk.advance(7 * time.Minute)
			}
			if n := tc.sends(ov, tc.target); n != 1 {
				t.Fatalf("catch-up resent a failing key on later passes: %d sends", n)
			}
		})
	}
}

func TestDeadLetterLeavesPending(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "docs/f.pdf"
	folder := projRoot + "/docs/f.pdf"

	t.Run("a failed send is not given up", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: pdfBody})
		ov, client := newFakeOV(t)
		ov.failWrites[folder] = -1
		js, s := setupStream(t)
		c := newConsumer(s3, client)
		c.MaxTries = 2
		clk := newFakeClock()
		c.Now = clk.now
		runConsumer(t, c, js)

		publish(t, js, eventJSON("create", key))
		waitFor(t, "the event settled", 10*time.Second, func() bool {
			cons, err := s.Consumer(ctx, durable)
			if err != nil {
				return false
			}
			info, err := cons.Info(ctx)
			return err == nil && info.AckFloor.Stream == 1 && info.NumAckPending == 0
		})
		wantPending(t, c, key, pdfBody, 1, clk.now().Add(15*time.Minute))
		if n := ov.addsTo(folder); n != 1 {
			t.Fatalf("the event path sent %d adds before the retry was due", n)
		}

		ov.mu.Lock()
		delete(ov.failWrites, folder)
		ov.mu.Unlock()
		clk.advance(15 * time.Minute)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if got, _ := c.Record.(*memRecord).get(key); got.Outcome != outcomeDelivered {
			t.Fatalf("catch-up did not deliver the pending version: record holds %+v", got)
		}
	})

	t.Run("dead-lettered", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{key: pdfBody})
		ov, client := newFakeOV(t)
		ov.failWrites[folder] = -1
		js, s := setupStream(t)
		c := newConsumer(s3, client)
		c.MaxTries = 2
		clk := newFakeClock()
		c.Now = clk.now
		rec := c.Record.(*memRecord)
		// The record cannot take the failures, so JetStream retries the event
		// until it dead-letters.
		rec.failPuts[key] = c.MaxTries
		runConsumer(t, c, js)

		publish(t, js, eventJSON("create", key))
		waitFor(t, "a dead letter", 10*time.Second, func() bool {
			_, err := s.GetLastMsgForSubject(ctx, stream.DeadSubject)
			return err == nil
		})
		waitFor(t, "the dead letter recorded", 5*time.Second, func() bool {
			_, ok := rec.get(key)
			return ok
		})
		wantPending(t, c, key, pdfBody, 1, clk.now().Add(15*time.Minute))

		ov.mu.Lock()
		delete(ov.failWrites, folder)
		ov.mu.Unlock()
		clk.advance(15 * time.Minute)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if got, _ := rec.get(key); got.Outcome != outcomeDelivered {
			t.Fatalf("catch-up did not deliver the dead-lettered version: record holds %+v", got)
		}
		c.recordFailureLocked(ctx, key, folder, etag(pdfBody))
		if got, _ := rec.get(key); got.Outcome != outcomeDelivered {
			t.Fatalf("a late dead letter overwrote the delivery: record holds %+v", got)
		}
	})
}

func TestFifthFailureIsFinal(t *testing.T) {
	ctx := context.Background()
	const key, body = prefix + "docs/z.md", "# z\n"
	uri := projRoot + "/docs/z.md"
	bucketFake, s3 := newFakeS3(t, map[string]string{key: body})
	ov, client := newFakeOV(t)
	ov.failWrites[uri] = -1
	c := newConsumer(s3, client)
	clk := newFakeClock()
	c.Now = clk.now
	rec := c.Record.(*memRecord)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	for _, wait := range retryAfterFailure {
		clk.advance(wait)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if n := ov.writesTo(uri); n != 5 {
		t.Fatalf("%d writes, want 5", n)
	}
	if got, _ := rec.get(key); got.ETag != etag(body) || got.Outcome != outcomeFailed {
		t.Fatalf("after the 5th failure the record holds %+v", got)
	}

	clk.advance(1000 * time.Hour)
	_ = c.HandleEvent(ctx, eventJSON("create", key))
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := ov.writesTo(uri); n != 5 {
		t.Fatalf("a failed version was sent again: %d writes", n)
	}

	// A new ETag starts afresh.
	bucketFake.set(key, body+"v2\n")
	_ = c.HandleEvent(ctx, eventJSON("create", key))
	if n := ov.writesTo(uri); n != 6 {
		t.Fatalf("a new version after a failed one: %d writes, want 6", n)
	}
	wantPending(t, c, key, body+"v2\n", 1, clk.now().Add(15*time.Minute))
}

// goldenCase is one row of testdata/sanitize_golden.json, which
// testdata/gen_sanitize_golden.py made by running OpenViking's own
// normalize_storage_target_uri inside its image.
type goldenCase struct {
	URI    string  `json:"uri"`
	Stored *string `json:"stored"`
	Error  string  `json:"error"`
}

func TestStorageNameMatchesOpenViking(t *testing.T) {
	raw, err := os.ReadFile("testdata/sanitize_golden.json")
	if err != nil {
		t.Fatal(err)
	}
	var table struct {
		Function string       `json:"function"`
		Image    string       `json:"image"`
		Cases    []goldenCase `json:"cases"`
	}
	if err := json.Unmarshal(raw, &table); err != nil {
		t.Fatal(err)
	}
	if table.Function != "openviking.utils.path_safety.normalize_storage_target_uri" || table.Image != "ghcr.io/jasperhg90/openviking:v0.5.6-2" {
		t.Fatalf("the table came from %q in %q, not OpenViking 0.5.6's function", table.Function, table.Image)
	}
	inTable := map[string]bool{}
	changed := 0
	for _, c := range table.Cases {
		inTable[c.URI] = true
		got, err := StorageURI(c.URI)
		switch {
		case c.Error != "" && err == nil:
			t.Errorf("%q: OpenViking refuses it (%s), the port gives %q", c.URI, c.Error, got)
		case c.Error == "" && c.Stored == nil:
			t.Errorf("%q: row has neither stored nor error", c.URI)
		case c.Error == "" && err != nil:
			t.Errorf("%q: OpenViking stores it at %q, the port refuses it: %v", c.URI, *c.Stored, err)
		case c.Error == "" && got != *c.Stored:
			t.Errorf("%q: OpenViking stores it at %q, the port says %q", c.URI, *c.Stored, got)
		}
		if c.Stored != nil && *c.Stored != c.URI {
			changed++
		}
	}
	keys := readRealKeys(t)
	if len(keys) != 1361 {
		t.Fatalf("testdata/real_keys.txt holds %d keys, want 1361", len(keys))
	}
	for _, k := range keys {
		p := prefixOf(k)
		if root, ok := prodMapping[p]; !ok || !inTable[root+strings.TrimPrefix(k, p)] {
			t.Errorf("real key %q is not in the golden table", k)
		}
	}
	t.Logf("%d cases, %d renamed", len(table.Cases), changed)
}

// replayJunk is what the operator never wants in OpenViking, written out
// here rather than taken from isJunk, so the replay checks the filter too.
var replayJunk = regexp.MustCompile(`(^|/)(\.claude|\.terraform|__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache|node_modules|\.venv|\.git)/` +
	`|(^|/)(\.DS_Store|\._[^/]*|(?i:thumbs\.db|desktop\.ini))$|(?i)\.(pyc|pyo|jsonl|log)$|^[^/]+/[^/]+/_state(/|$)`)

// replayBody is what the replay puts in a key: nothing for the files that
// are blank in a repository, else text or a binary-looking body by type.
func replayBody(key string) string {
	switch path.Base(key) {
	case "__init__.py", ".gitkeep", "py.typed":
		return ""
	}
	if isUpload(key) {
		return "%PDF-1.7 body of " + key
	}
	return "# " + key + "\n"
}

func TestReplayRealKeys(t *testing.T) {
	ctx := context.Background()
	keys := readRealKeys(t)
	objects := map[string]string{}
	for _, k := range keys {
		objects[k] = replayBody(k)
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	c.Map = prodMapping
	rec := c.Record.(*memRecord)

	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("first pass: %v", err)
	}
	sends := 0
	for _, k := range keys {
		p := prefixOf(k)
		loc := stored(t, prodMapping[p]+strings.TrimPrefix(k, p))
		d, ok := rec.get(k)
		switch {
		case replayJunk.MatchString(k):
			if ok {
				t.Errorf("junk %s has a record entry %+v", k, d)
			}
			if ov.has(loc) {
				t.Errorf("junk %s reached OpenViking at %s", k, loc)
			}
		case objects[k] == "":
			if d.Outcome != outcomeSkipped || len(ov.payload(loc)) != 0 || ov.isFile(loc) {
				t.Errorf("blank %s: record %+v, OpenViking holds %v", k, d, ov.under(loc))
			}
		default:
			sends++
			if d.Outcome != outcomeDelivered {
				t.Errorf("%s: record %+v, want delivered", k, d)
			}
			if isUpload(k) && len(ov.payload(loc)) == 0 {
				t.Errorf("%s: no upload at %s", k, loc)
			}
			if !isUpload(k) && ov.content(loc) != objects[k] {
				t.Errorf("%s: %s holds %q", k, loc, ov.content(loc))
			}
		}
	}
	first := ov.changes()
	var writes, adds int
	for _, ch := range first {
		kind, target, _ := strings.Cut(ch, " ")
		switch kind {
		case "write", "add":
			if s, err := StorageURI(target); err != nil || s != target {
				t.Errorf("%s went to %q, not the name OpenViking stores", kind, target)
			}
			if kind == "write" {
				writes++
			} else {
				adds++
			}
		case "delete":
			t.Errorf("the first pass over an empty OpenViking deleted: %s", ch)
		}
	}
	if writes+adds != sends {
		t.Errorf("first pass sent %d writes and %d adds for %d keys", writes, adds, sends)
	}

	for pass := 2; pass <= 3; pass++ {
		before := len(ov.changes())
		if err := c.CatchUp(ctx); err != nil {
			t.Fatalf("pass %d: %v", pass, err)
		}
		if extra := ov.changes()[before:]; len(extra) != 0 {
			t.Fatalf("pass %d changed OpenViking %d times: %v", pass, len(extra), extra[:min(len(extra), 20)])
		}
	}
	t.Logf("%d keys, %d sent (%d writes, %d adds)", len(keys), sends, writes, adds)
}

// reportName is a key name whose stored folder is cut to 50 code points,
// dropping ".pdf".
const (
	reportName   = "[ABC-1234] Shipping the quarterly report - TEAM BOARD.pdf"
	reportStored = "ABC-1234_Shipping_the_quarterly_report_-_TEAM_BOAR"
)

func TestRenamedUploadKept(t *testing.T) {
	ctx := context.Background()
	pdfKey := prefix + "files/" + reportName
	txtKey := prefix + "notes/Week 1- Kickoff.md"
	_, s3 := newFakeS3(t, map[string]string{pdfKey: pdfBody, txtKey: "# kickoff\n"})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	pdfAt := projRoot + "/files/" + reportStored
	txtAt := projRoot + "/notes/Week_1-_Kickoff.md"

	for _, k := range []string{pdfKey, txtKey} {
		if err := c.HandleEvent(ctx, eventJSON("create", k)); err != nil {
			t.Fatal(err)
		}
	}
	for range 2 {
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if len(ov.payload(pdfAt)) == 0 {
		t.Errorf("the renamed upload folder %s was emptied", pdfAt)
	}
	if ov.content(txtAt) != "# kickoff\n" {
		t.Errorf("the renamed text file %s holds %q", txtAt, ov.content(txtAt))
	}
	for _, ch := range ov.changes() {
		if strings.HasPrefix(ch, "delete") {
			t.Errorf("catch-up deleted delivered content: %s", ch)
		}
	}
	if n, m := ov.addsTo(pdfAt), ov.writesTo(txtAt); n != 1 || m != 1 {
		t.Errorf("%d adds and %d writes, want one each", n, m)
	}
}

func TestRenamedServerErrorAccepted(t *testing.T) {
	ctx := context.Background()
	const key = prefix + "files/Design review - Release Gate.pdf"
	nul := strings.Repeat("\x00", 64) + "%PDF"
	_, s3 := newFakeS3(t, map[string]string{key: nul})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)
	at := projRoot + "/files/Design_review_-_Release_Gate.pdf"

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatalf("a 500 that stored the file under its renamed folder was not acked: %v", err)
	}
	if got, _ := c.Record.(*memRecord).get(key); got.Outcome != outcomeDelivered || got.Location != at {
		t.Fatalf("record holds %+v, want delivered at %s", got, at)
	}
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.calls(http.MethodPost, "/api/v1/resources")); n != 1 {
		t.Fatalf("%d adds, want 1", n)
	}
	if len(ov.payload(at)) == 0 {
		t.Fatal("the stored files are gone")
	}
}

func TestResponseLocationRecorded(t *testing.T) {
	ctx := context.Background()
	const txtKey = prefix + "docs/plan.md"
	pdfKey := prefix + "files/" + reportName
	bucketFake, s3 := newFakeS3(t, map[string]string{txtKey: "# plan\n", pdfKey: pdfBody})
	ov, client := newFakeOV(t)
	txtAt := projRoot + "/moved/plan.md"
	pdfAt := projRoot + "/files/elsewhere"
	ov.relocate[projRoot+"/docs/plan.md"] = txtAt
	ov.relocate[projRoot+"/files/"+reportStored] = pdfAt
	c := newConsumer(s3, client)
	logs := captureLog(c)
	rec := c.Record.(*memRecord)

	for _, k := range []string{txtKey, pdfKey} {
		if err := c.HandleEvent(ctx, eventJSON("create", k)); err != nil {
			t.Fatal(err)
		}
	}
	if got, _ := rec.get(txtKey); got.Location != txtAt || got.Outcome != outcomeDelivered {
		t.Errorf("text record %+v, want delivered at %s", got, txtAt)
	}
	if got, _ := rec.get(pdfKey); got.Location != pdfAt || got.Outcome != outcomeDelivered {
		t.Errorf("upload record %+v, want delivered at %s", got, pdfAt)
	}
	for _, k := range []string{txtKey, pdfKey} {
		if lines := logs.lines("predicted"); len(lines) != 2 || !strings.Contains(strings.Join(lines, "\n"), k) {
			t.Errorf("no mismatch logged for %s: %v", k, lines)
		}
	}
	before := len(ov.changes())
	for range 2 {
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if extra := ov.changes()[before:]; len(extra) != 0 {
		t.Fatalf("catch-up touched the recorded locations: %v", extra)
	}
	if ov.content(txtAt) != "# plan\n" || len(ov.payload(pdfAt)) == 0 {
		t.Fatal("a recorded location lost its content")
	}

	// A record that cannot be read hides the recorded location, so the pass
	// deletes nothing.
	rec.failGets[txtKey] = -1
	if err := c.CatchUp(ctx); err == nil {
		t.Fatal("a pass with an unreadable record reported no error")
	}
	if ov.content(txtAt) != "# plan\n" {
		t.Fatal("an unreadable record let the pass delete a recorded location")
	}

	// A key that leaves the bucket is deleted where OpenViking stored it,
	// not where the rule predicted.
	delete(rec.failGets, txtKey)
	for _, k := range []string{txtKey, pdfKey} {
		bucketFake.del(k)
		if err := c.HandleEvent(ctx, eventJSON("delete", k)); err != nil {
			t.Fatal(err)
		}
	}
	if ov.content(txtAt) != "" || len(ov.payload(pdfAt)) != 0 {
		t.Fatal("a key that left the bucket was not deleted at its recorded location")
	}
}

func TestUploadKeepsRawName(t *testing.T) {
	ctx := context.Background()
	key := prefix + "files/" + reportName
	_, s3 := newFakeS3(t, map[string]string{key: pdfBody})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", key)); err != nil {
		t.Fatal(err)
	}
	uploads := ov.calls(http.MethodPost, "/api/v1/resources/temp_upload")
	adds := ov.calls(http.MethodPost, "/api/v1/resources")
	if len(uploads) != 1 || uploads[0].FileName != reportName {
		t.Fatalf("temp_upload file name %+v, want %q", uploads, reportName)
	}
	if len(adds) != 1 || adds[0].Body["source_name"] != reportName || adds[0].Body["to"] != projRoot+"/files/"+reportStored {
		t.Fatalf("add %+v, want source_name %q and to the stored folder", adds, reportName)
	}
}

func TestCollidingKeysRefused(t *testing.T) {
	ctx := context.Background()

	t.Run("both present: the lexically first is sent", func(t *testing.T) {
		first := prefix + "files/Team Metrics.pdf"
		second := prefix + "files/Team _ Metrics.pdf"
		_, s3 := newFakeS3(t, map[string]string{first: pdfBody + " one", second: pdfBody + " two"})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		logs := captureLog(c)
		at := projRoot + "/files/Team_Metrics.pdf"

		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		uploads := ov.calls(http.MethodPost, "/api/v1/resources/temp_upload")
		if len(uploads) != 1 || uploads[0].FileName != "Team Metrics.pdf" || ov.addsTo(at) != 1 {
			t.Fatalf("want one upload of Team Metrics.pdf to %s, got %+v", at, uploads)
		}
		if got, _ := c.Record.(*memRecord).get(second); got.Outcome != outcomeCollision {
			t.Fatalf("second key's record %+v, want a collision", got)
		}
		if len(logs.lines("collides")) == 0 {
			t.Fatal("the collision was not logged")
		}
		if err := c.HandleEvent(ctx, eventJSON("create", second)); err != nil {
			t.Fatal(err)
		}
		before := len(ov.changes())
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if extra := ov.changes()[before:]; len(extra) != 0 || ov.addsTo(at) != 1 {
			t.Fatalf("the colliding key was sent: %v", ov.changes())
		}
	})

	t.Run("the key holding the location keeps it", func(t *testing.T) {
		holder := prefix + "notes/a_b.md"
		late := prefix + "notes/a b.md"
		bucketFake, s3 := newFakeS3(t, map[string]string{holder: "holder\n"})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		rec := c.Record.(*memRecord)
		at := projRoot + "/notes/a_b.md"

		if err := c.HandleEvent(ctx, eventJSON("create", holder)); err != nil {
			t.Fatal(err)
		}
		bucketFake.set(late, "late\n")
		if err := c.HandleEvent(ctx, eventJSON("create", late)); err != nil {
			t.Fatal(err)
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if ov.content(at) != "holder\n" || ov.writesTo(at) != 1 {
			t.Fatalf("%s holds %q after %d writes, want the holder's one write", at, ov.content(at), ov.writesTo(at))
		}
		if got, _ := rec.get(late); got.Outcome != outcomeCollision {
			t.Fatalf("late key's record %+v, want a collision", got)
		}

		// A later version of the holder that OpenViking refuses keeps its
		// claim: the late key, first by name, is still not sent.
		d, _ := rec.get(holder)
		rec.set(holder, Delivery{ETag: d.ETag, Outcome: outcomeRefused})
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if ov.content(at) != "holder\n" || ov.writesTo(at) != 1 {
			t.Fatalf("a refused holder lost %s to the late key", at)
		}
		rec.set(holder, d)

		// The colliding key leaves: the holder's file stays.
		bucketFake.del(late)
		if err := c.HandleEvent(ctx, eventJSON("delete", late)); err != nil {
			t.Fatal(err)
		}
		if ov.content(at) != "holder\n" {
			t.Fatal("removing the colliding key removed the holder's file")
		}

		// The holder leaves while the other key is back: the next pass sends
		// the other key once, and nothing deletes the file in between.
		bucketFake.set(late, "late\n")
		if err := c.HandleEvent(ctx, eventJSON("create", late)); err != nil {
			t.Fatal(err)
		}
		bucketFake.del(holder)
		if err := c.HandleEvent(ctx, eventJSON("delete", holder)); err != nil {
			t.Fatal(err)
		}
		for _, ch := range ov.changes() {
			if strings.HasPrefix(ch, "delete") {
				t.Fatalf("a collision path deleted: %s", ch)
			}
		}
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if ov.content(at) != "late\n" || ov.writesTo(at) != 2 {
			t.Fatalf("%s holds %q after %d writes, want the second key sent once", at, ov.content(at), ov.writesTo(at))
		}
		before := len(ov.changes())
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if extra := ov.changes()[before:]; len(extra) != 0 {
			t.Fatalf("a later pass changed OpenViking: %v", extra)
		}
	})
}

func TestTextFolderGhost(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	const gone = prefix + "docs/old/a.md"
	bucketFake, s3 := newFakeS3(t, map[string]string{prefix + "docs/keep.md": "keep", prefix + "docs/later/new.md": "new", gone: "a"})
	ov, client := newFakeOV(t)
	ov.seed(d+"/keep.md", d+"/old/a.md", d+"/later/stale.md")
	c := newConsumer(s3, client)
	clock := newFakeClock()
	c.Now = clock.now
	// new.md waits on a failed send, so the pass removes stale.md from a
	// folder it still wants and empties it.
	c.Record.(*memRecord).set(prefix+"docs/later/new.md", Delivery{ETag: etag("new"), Outcome: outcomePending, Failures: 1, NotBefore: clock.now().Add(time.Hour)})

	// The last text file in docs/old leaves: its folder stays listed as a
	// ghost, and that is not a failure.
	bucketFake.del(gone)
	for range 2 {
		if err := c.HandleEvent(ctx, eventJSON("delete", gone)); err != nil {
			t.Fatalf("emptying a text folder failed: %v", err)
		}
	}
	if !ov.has(d+"/old") || len(ov.under(d+"/old")) != 0 {
		t.Fatalf("the fake did not leave docs/old as an empty ghost: %v", ov.under(d+"/old"))
	}
	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("a pass over a ghost text folder failed: %v", err)
	}
	if ov.isFile(d + "/later/stale.md") {
		t.Fatal("stale.md survived")
	}
	mid := len(ov.changes())
	for range 2 {
		if err := c.CatchUp(ctx); err != nil {
			t.Fatalf("a later pass failed: %v", err)
		}
	}
	if extra := ov.changes()[mid:]; len(extra) != 0 {
		t.Fatalf("a ghost was deleted again: %v", extra)
	}
	for _, ch := range ov.changes() {
		if ch == "delete "+d+"/old recursive=true" && strings.Count(strings.Join(ov.changes(), "\n"), ch) > 1 {
			t.Fatalf("docs/old was deleted more than once: %v", ov.changes())
		}
	}
	if !ov.isFile(d + "/keep.md") {
		t.Fatal("keep.md was removed")
	}
}

func TestMigrationFromProductionState(t *testing.T) {
	ctx := context.Background()
	clock := newFakeClock()
	var (
		renamedText = prefix + "notes/Week 1- Kickoff.md"
		renamedPDF  = prefix + "files/Notes-Release gate-101126-123108.pdf"
		deletedText = prefix + "notes/Garden Path.txt"
		deletedPDF  = prefix + "files/Design review - Release Gate.pdf"
		stale       = prefix + "docs/stale.md"
		staleLater  = prefix + "docs/later.md"
		landed      = prefix + "files/" + reportName
		changed     = prefix + "docs/changed.md"
		plain       = prefix + "docs/plain.md"
		junkText    = prefix + ".claude/settings.json"
		junkLog     = prefix + "logs/run.jsonl"
	)
	at := func(key string) string { return stored(t, projRoot+"/"+strings.TrimPrefix(key, prefix)) }
	objects := map[string]string{
		renamedText: "# kickoff\n", renamedPDF: pdfBody + " gate", deletedText: "path\n", deletedPDF: pdfBody + " review",
		stale: "# stale v2\n", staleLater: "# later v2\n", landed: pdfBody + " report", changed: "# changed v3\n", plain: "# plain\n",
		junkText: "{}", junkLog: "{\"a\":1}\n",
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	// What OpenViking holds after the old consumer: renamed copies, newer than
	// their objects; a renamed folder it deleted, now a ghost; copies of two
	// keys older than the update that failed; a renamed upload that landed
	// after a 500; junk; and a ghost of a folder that held a deleted key.
	ov.seed(at(renamedText), at(changed), at(plain), projRoot+"/.claude/settings.json")
	ov.seedAdd(at(renamedPDF), pdfBody+" gate")
	ov.seedAdd(at(landed), pdfBody+" report")
	ov.seedAdd(projRoot+"/logs/run.jsonl", "{}")
	ov.seedAdd(at(deletedPDF), pdfBody+" review")
	ov.seed(at(stale), at(staleLater), projRoot+"/docs/gone/x.md")
	ov.age(at(stale), 2*time.Hour)
	ov.age(at(staleLater), 2*time.Hour)
	for _, u := range []string{at(deletedPDF), projRoot + "/docs/gone"} {
		if _, err := client.Delete(ctx, u, true); err != nil {
			t.Fatal(err)
		}
	}
	setup := len(ov.changes())

	old := newMemRecord()
	due, later := clock.now().Add(-time.Minute), clock.now().Add(3*time.Hour)
	for _, k := range []string{renamedText, renamedPDF, deletedText, deletedPDF, plain} {
		old.set(k, Delivery{ETag: etag(objects[k]), Outcome: outcomeDelivered})
	}
	old.set(stale, Delivery{ETag: etag(objects[stale]), Outcome: outcomePending, Failures: 2, NotBefore: due})
	old.set(staleLater, Delivery{ETag: etag(objects[staleLater]), Outcome: outcomePending, Failures: 1, NotBefore: later})
	old.set(landed, Delivery{ETag: etag(objects[landed]), Outcome: outcomePending, Failures: 3, NotBefore: due})
	old.set(changed, Delivery{ETag: etag("# changed v2\n"), Outcome: outcomePending, Failures: 1, NotBefore: due})
	old.set(prefix+"docs/removed.md", Delivery{ETag: etag("x"), Outcome: outcomePending, Failures: 1, NotBefore: due})
	old.set(junkText, Delivery{ETag: etag(objects[junkText]), Outcome: outcomeRefused})

	c := newConsumer(s3, client)
	c.Now = clock.now
	rec := c.Record.(*memRecord)
	if err := c.CarryOver(ctx, old); err != nil {
		t.Fatal(err)
	}
	wantCarried := map[string]Delivery{
		stale:      {ETag: etag(objects[stale]), Outcome: outcomePending, Failures: 2, NotBefore: due, Carried: true},
		staleLater: {ETag: etag(objects[staleLater]), Outcome: outcomePending, Failures: 1, NotBefore: later, Carried: true},
		landed:     {ETag: etag(objects[landed]), Outcome: outcomePending, Failures: 3, NotBefore: due, Carried: true},
	}
	carried := func() map[string]Delivery {
		out := map[string]Delivery{}
		for k, d := range rec.m {
			if strings.HasPrefix(k, prefix) {
				out[k] = d
			}
		}
		return out
	}
	if got := carried(); fmt.Sprint(got) != fmt.Sprint(wantCarried) {
		t.Fatalf("carried %v, want %v", got, wantCarried)
	}
	// Only once: a second start takes nothing more.
	old.set(plain, Delivery{ETag: etag(objects[plain]), Outcome: outcomePending, Failures: 1, NotBefore: due})
	if err := c.CarryOver(ctx, old); err != nil {
		t.Fatal(err)
	}
	if got := carried(); fmt.Sprint(got) != fmt.Sprint(wantCarried) {
		t.Fatalf("a second start carried more: %v", got)
	}

	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("first pass: %v", err)
	}
	for _, k := range []string{renamedText, changed, plain, stale} {
		if n := ov.writesTo(at(k)); n != map[bool]int{true: 1, false: 0}[k == stale] {
			t.Errorf("%s written %d times", k, n)
		}
	}
	for _, k := range []string{renamedPDF, landed} {
		if n := ov.addsTo(at(k)); n != 0 {
			t.Errorf("present upload %s sent %d times", k, n)
		}
	}
	if n := ov.writesTo(at(deletedText)); n != 1 || ov.content(at(deletedText)) != "path\n" {
		t.Errorf("deleted text sent %d times, holds %q", n, ov.content(at(deletedText)))
	}
	if n := ov.addsTo(at(deletedPDF)); n != 1 || len(ov.payload(at(deletedPDF))) == 0 {
		t.Errorf("deleted upload sent %d times", n)
	}
	if n := ov.writesTo(at(staleLater)); n != 0 {
		t.Errorf("later.md sent before its retry time")
	}
	for _, k := range []string{renamedText, renamedPDF, deletedText, deletedPDF, stale, landed, changed, plain} {
		if d, _ := rec.get(k); d.Outcome != outcomeDelivered || d.ETag != etag(objects[k]) {
			t.Errorf("%s: record %+v, want this version delivered", k, d)
		}
	}
	for _, u := range []string{projRoot + "/.claude", projRoot + "/logs"} {
		if p := ov.payload(u); len(p) != 0 {
			t.Errorf("junk survived: %v", p)
		}
	}
	for _, ch := range ov.changes()[setup:] {
		if strings.Contains(ch, "/docs/gone ") {
			t.Errorf("the ghost was deleted again: %s", ch)
		}
	}

	before := len(ov.changes())
	if err := c.CatchUp(ctx); err != nil {
		t.Fatalf("second pass: %v", err)
	}
	if extra := ov.changes()[before:]; len(extra) != 0 {
		t.Fatalf("the second pass changed OpenViking: %v", extra)
	}

	clock.advance(4 * time.Hour)
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if n := ov.writesTo(at(staleLater)); n != 1 || ov.content(at(staleLater)) != "# later v2\n" {
		t.Fatalf("later.md sent %d times once due, holds %q", n, ov.content(at(staleLater)))
	}
	before = len(ov.changes())
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if extra := ov.changes()[before:]; len(extra) != 0 {
		t.Fatalf("a pass after the retry changed OpenViking: %v", extra)
	}
}

// TestOpenVikingChangesLogged checks that each write, upload and delete the
// consumer makes in OpenViking leaves one INFO line naming its URI, and that a
// delete of a path OpenViking did not hold leaves none.
func TestOpenVikingChangesLogged(t *testing.T) {
	ctx := context.Background()
	d := projRoot + "/docs"
	_, s3 := newFakeS3(t, map[string]string{
		prefix + "docs/note.md": "# note\n",
		prefix + "docs/pic.png": pngV1,
	})
	ov, client := newFakeOV(t)
	ov.seed(d + "/old.md")
	c := newConsumer(s3, client)
	logs := captureLog(c)

	for _, ev := range [][2]string{
		{"create", prefix + "docs/note.md"},
		{"create", prefix + "docs/pic.png"},
		{"delete", prefix + "docs/old.md"},
		{"delete", prefix + "docs/never.md"},
	} {
		if err := c.HandleEvent(ctx, eventJSON(ev[0], ev[1])); err != nil {
			t.Fatalf("%s %s: %v", ev[0], ev[1], err)
		}
	}

	for _, want := range []struct {
		msg, uri string
		n        int
	}{
		{"OpenViking file written", d + "/note.md", 1},
		{"OpenViking file uploaded", d + "/pic.png", 1},
		{"OpenViking path deleted", d + "/old.md", 1},
		{"OpenViking path deleted", d + "/never.md", 0},
	} {
		var got int
		for _, line := range logs.lines(want.msg) {
			if !strings.Contains(line, "level=INFO") {
				t.Errorf("%q logged at the wrong level: %s", want.msg, line)
			}
			if slices.Contains(strings.Fields(line), "uri="+want.uri) {
				got++
			}
		}
		if got != want.n {
			t.Errorf("%q for %s: %d lines, want %d", want.msg, want.uri, got, want.n)
		}
	}
}
