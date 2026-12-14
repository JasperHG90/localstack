package consumer

import (
	"context"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"
	"time"
)

const memRoot = "viking://user/jasper/memories"

// backfillObjects is a bucket with four `.okf/` groups (the files directly
// in `.okf/`, components, decisions and notes) and what the backfill must
// leave out: generated index.md files, a picture, and Markdown outside
// `.okf/`.
func backfillObjects() map[string]string {
	return map[string]string{
		prefix + ".okf/summary.md":                  "# Summary\n\nThe otter relay carries kelp reports.\n",
		prefix + ".okf/manifesto.md":                "# Manifesto\n\nEvery heron gate stays shut at night.\n",
		prefix + ".okf/index.md":                    "# index\n",
		prefix + ".okf/components/otter-relay.md":   "# Otter relay\n\nListens on port 47012.\n",
		prefix + ".okf/components/heron-gate.md":    "# Heron gate\n\nOpens for the kelp barge.\n",
		prefix + ".okf/components/index.md":         "# components index\n",
		prefix + ".okf/decisions/0001-use-kelp.md":  "# 0001 Use kelp\n\nKelp over seagrass.\n",
		prefix + ".okf/notes/wren notes.md":         "# Wren notes\n\nThe wren nests by the gate.\n",
		prefix + ".okf/architecture/relay-map.png":  "PNG-BYTES",
		prefix + "docs/how-to/feed-the-otters.md":   "# Feed the otters\n",
		prefix + "_state/manifest.json":             "{}",
		prefix + ".okf/decisions/0002-use-tide.txt": "Tide tables.\n",
	}
}

// backfillFraming is the first message of every backfill session for the
// files in group.
func backfillFraming(group string) string {
	return "Backfill of JasperHG90/localstack: the current text of the files in " + group + "/.\n" +
		"Keep each memory's source file viking:// URI in the memory text as a link."
}

// backfillWant maps the message the backfill must send for each Markdown
// file under `.okf/` to that file's group.
func backfillWant(t *testing.T, objects map[string]string) map[string]string {
	t.Helper()
	want := map[string]string{}
	for key, text := range objects {
		rel := strings.TrimPrefix(key, prefix)
		if !strings.HasPrefix(rel, ".okf/") || !strings.HasSuffix(rel, ".md") || filepath.Base(rel) == "index.md" {
			continue
		}
		group := filepath.Dir(rel)
		if parts := strings.Split(rel, "/"); len(parts) > 2 {
			group = ".okf/" + parts[1]
		}
		uri := stored(t, projRoot+"/"+rel)
		want["Added file "+uri+" (full text):\n\n"+text] = group
	}
	return want
}

// seedMemories puts a small memory tree in the fake and returns its files,
// summaries included, with their text.
func seedMemories(ov *fakeOV) map[string]string {
	ov.mu.Lock()
	defer ov.mu.Unlock()
	ov.dirs[memRoot] = true
	ov.put(memRoot+"/entities/otter_relay.md", "The otter relay listens on port 47012.")
	ov.put(memRoot+"/entities/heron_gate.md", "The heron gate opens for the kelp barge.")
	ov.put(memRoot+"/preferences/tea.md", "Prefers kelp tea.")
	out := map[string]string{}
	for uri, text := range ov.files {
		if strings.HasPrefix(uri, memRoot+"/") {
			out[uri] = text
		}
	}
	return out
}

// backfillKeys lists the delivery record's backfill entries.
func backfillKeys(c *Consumer) []string {
	keys, _ := c.Record.Keys(context.Background())
	var out []string
	for _, k := range keys {
		if strings.HasPrefix(k, "\x00backfill/") {
			out = append(out, k)
		}
	}
	slices.Sort(out)
	return out
}

func TestBackfillSessionPerFolder(t *testing.T) {
	ctx := context.Background()
	objects := backfillObjects()
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	seedMemories(ov)
	c := newConsumer(s3, client)

	if err := c.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup")); err != nil {
		t.Fatal(err)
	}

	want := backfillWant(t, objects)
	logs, order := sessionLogs(ov)
	if len(order) != 4 {
		t.Fatalf("want 4 sessions, one per group, got %d: %v", len(order), order)
	}
	seen := map[string]int{}
	groups := map[string]bool{}
	for _, id := range order {
		l := logs[id]
		if len(l.creates) != 1 || !reflect.DeepEqual(l.creates[0]["memory_policy"], policyWant) {
			t.Fatalf("session %s: creates %+v, want one with memory_policy %v", id, l.creates, policyWant)
		}
		if len(l.messages) < 2 {
			t.Fatalf("session %s holds %d messages", id, len(l.messages))
		}
		group := want[l.messages[1]]
		if l.messages[0] != backfillFraming(group) {
			t.Errorf("session %s: first message %q, want the framing for %s", id, l.messages[0], group)
		}
		if groups[group] {
			t.Errorf("group %s has more than one session", group)
		}
		groups[group] = true
		for _, m := range l.messages[1:] {
			g, ok := want[m]
			switch {
			case !ok:
				t.Errorf("session %s: message %.120q is not one file's whole text with its URI", id, m)
			case g != group:
				t.Errorf("session %s mixes %s and %s", id, group, g)
			}
			seen[m]++
		}
		if l.commits != 1 || !l.committedLast {
			t.Errorf("session %s: %d commits, last after the messages: %v", id, l.commits, l.committedLast)
		}
	}
	for m := range want {
		if seen[m] != 1 {
			t.Errorf("file message %.80q sent %d times, want once", m, seen[m])
		}
	}
	if _, ok := want["Added file "+projRoot+"/.okf/notes/wren_notes.md (full text):\n\n"+objects[prefix+".okf/notes/wren notes.md"]]; !ok {
		t.Fatal("the file with a space is not cited by the name OpenViking stores")
	}
	if got := ov.changes(); len(got) != 0 {
		t.Fatalf("backfill changed OpenViking files: %v", got)
	}
}

func TestBackfillSplitsLargeFolder(t *testing.T) {
	ctx := context.Background()
	objects := map[string]string{
		prefix + ".okf/components/a-alpha.md":   "# Alpha\n\n" + filler(30*1024, "alpha"),
		prefix + ".okf/components/b-beta.md":    "# Beta\n\n" + filler(30*1024, "beta"),
		prefix + ".okf/components/c-gamma.md":   "# Gamma\n\n" + filler(30*1024, "gamma"),
		prefix + ".okf/components/d-delta.md":   "# Delta\n\n" + filler(100*1024, "delta"),
		prefix + ".okf/components/e-epsilon.md": "# Epsilon\n\n" + filler(20*1024, "epsilon"),
		prefix + ".okf/decisions/0001-zeta.md":  "# Zeta\n",
	}
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	seedMemories(ov)

	// Each task stays running until a timer completes it, so a session
	// opened before the last commit's task completed finds a task still
	// running.
	ov.taskStatus = func(string) string { return "running" }
	var overlaps []string
	ov.afterSession = func(req ovRequest) {
		switch {
		case req.Path == "/api/v1/sessions":
			ov.mu.Lock()
			for tid, task := range ov.tasks {
				if task.status != "completed" {
					overlaps = append(overlaps, req.Body["session_id"].(string)+" opened while "+tid+" was "+task.status)
				}
			}
			ov.mu.Unlock()
		case strings.HasSuffix(req.Path, "/commit"):
			go func() {
				time.Sleep(50 * time.Millisecond)
				ov.mu.Lock()
				for _, task := range ov.tasks {
					task.status = "completed"
				}
				ov.mu.Unlock()
			}()
		}
	}
	c := newConsumer(s3, client)

	if err := c.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup")); err != nil {
		t.Fatal(err)
	}

	want := backfillWant(t, objects)
	logs, order := sessionLogs(ov)
	components := 0
	seen := map[string]int{}
	for _, id := range order {
		l := logs[id]
		size := 0
		for _, m := range l.messages {
			size += len(m)
		}
		if size > chunkCap && len(l.messages) != 2 {
			t.Errorf("session %s holds %d bytes in %d messages, over the cap with more than one file", id, size, len(l.messages))
		}
		if l.messages[0] == backfillFraming(".okf/components") {
			components++
		}
		for _, m := range l.messages[1:] {
			if _, ok := want[m]; !ok {
				t.Errorf("session %s: message %.120q is not one file's whole text", id, m)
			}
			seen[m]++
		}
		if l.commits != 1 {
			t.Errorf("session %s: %d commits", id, l.commits)
		}
	}
	for m := range want {
		if seen[m] != 1 {
			t.Errorf("file message %.80q sent %d times, want once in one session", m, seen[m])
		}
	}
	if components < 3 {
		t.Errorf("components went in %d sessions, want it split into at least 3", components)
	}
	if len(overlaps) > 0 {
		t.Errorf("sessions in flight at once: %v", overlaps)
	}
	ov.mu.Lock()
	peak := ov.maxPushInFlight
	ov.mu.Unlock()
	if peak > 1 {
		t.Errorf("%d session requests in flight at once, want one", peak)
	}
}

func TestBackfillBacksUpFirst(t *testing.T) {
	ctx := context.Background()

	t.Run("the memory tree is copied before the first session", func(t *testing.T) {
		_, s3 := newFakeS3(t, backfillObjects())
		ov, client := newFakeOV(t)
		memories := seedMemories(ov)
		c := newConsumer(s3, client)
		dir := filepath.Join(t.TempDir(), "backup")

		if err := c.Backfill(ctx, prefix, dir); err != nil {
			t.Fatal(err)
		}

		for uri, text := range memories {
			got, err := os.ReadFile(filepath.Join(dir, strings.TrimPrefix(uri, "viking://")))
			if err != nil || string(got) != text {
				t.Errorf("backup of %s holds %q, %v, want %q", uri, got, err, text)
			}
		}
		ov.mu.Lock()
		defer ov.mu.Unlock()
		lastRead, firstSession := -1, -1
		for i, r := range ov.requests {
			if r.Path == "/api/v1/content/read" {
				lastRead = i
			}
			if isSessionPath(r.Path) && firstSession < 0 {
				firstSession = i
			}
		}
		if lastRead < 0 || firstSession < 0 || firstSession < lastRead {
			t.Fatalf("last memory read at request %d, first session request at %d, want every read first", lastRead, firstSession)
		}
	})

	failures := map[string]func(ov *fakeOV, dir string){
		"a memory file that cannot be read": func(ov *fakeOV, _ string) {
			ov.failRead = memRoot + "/entities/heron_gate.md"
		},
		"a memory folder OpenViking does not list": func(ov *fakeOV, _ string) {
			ov.mu.Lock()
			delete(ov.dirs, memRoot)
			ov.mu.Unlock()
		},
		"a backup folder that already exists": func(_ *fakeOV, dir string) {
			if err := os.MkdirAll(dir, 0o700); err != nil {
				t.Fatal(err)
			}
		},
	}
	for name, fail := range failures {
		t.Run("nothing is sent after "+name, func(t *testing.T) {
			_, s3 := newFakeS3(t, backfillObjects())
			ov, client := newFakeOV(t)
			seedMemories(ov)
			c := newConsumer(s3, client)
			dir := filepath.Join(t.TempDir(), "backup")
			fail(ov, dir)

			if err := c.Backfill(ctx, prefix, dir); err == nil {
				t.Fatal("backfill succeeded without a backup")
			}
			if n := ov.sessionRequests(); n != 0 {
				t.Fatalf("%d session requests after a failed backup, want none", n)
			}
			if keys := backfillKeys(c); len(keys) != 0 {
				t.Fatalf("record holds backfill entries %q after a failed backup", keys)
			}
		})
	}
}

func TestBackfillRerunAndReadOnly(t *testing.T) {
	ctx := context.Background()
	objects := backfillObjects()
	_, s3 := newFakeS3(t, objects)
	ov, client := newFakeOV(t)
	seedMemories(ov)
	c := newConsumer(s3, client)

	// The first run stops after the second session's create and first file
	// message, before its commit.
	runCtx, cancel := context.WithCancel(ctx)
	var cut string
	ov.afterSession = func(req ovRequest) {
		if created := ov.creates(); len(created) == 2 && req.Path == "/api/v1/sessions/"+created[1]+"/messages" && len(ov.sessionsOf(created[1])) == 2 {
			cut = created[1]
			cancel()
			time.Sleep(50 * time.Millisecond)
		}
	}
	if err := c.Backfill(runCtx, prefix, filepath.Join(t.TempDir(), "backup-1")); err == nil {
		t.Fatal("the cut run reported success")
	}
	ov.afterSession = nil
	if cut == "" {
		t.Fatal("the first run never reached the second session")
	}

	recorded := backfillKeys(c)
	if len(recorded) != 2 {
		t.Fatalf("after the cut run the record holds backfill entries %q, want two", recorded)
	}
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if got := backfillKeys(c); !slices.Equal(got, recorded) {
		t.Fatalf("catch-up changed the backfill entries from %q to %q", recorded, got)
	}

	before := ov.creates()
	restarted := newConsumer(s3, client)
	restarted.Record = c.Record
	if err := restarted.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup-2")); err != nil {
		t.Fatal(err)
	}
	for _, id := range ov.creates()[len(before):] {
		if slices.Contains(before, id) {
			t.Errorf("the rerun created session %s again", id)
		}
	}

	logs, order := sessionLogs(ov)
	if len(order) != 4 {
		t.Fatalf("want 4 sessions across both runs, got %v", order)
	}
	for _, id := range order {
		l := logs[id]
		if len(l.creates) != 1 || l.commits != 1 {
			t.Errorf("session %s: %d creates, %d commits, want one each", id, len(l.creates), l.commits)
		}
		if dup := len(l.messages) - len(slices.Compact(slices.Sorted(slices.Values(l.messages)))); dup != 0 {
			t.Errorf("session %s got %d messages twice", id, dup)
		}
	}
	if got := len(logs[cut].messages); got < 3 {
		t.Errorf("the cut session %s holds %d messages, want the rest sent into it", cut, got)
	}

	sent := ov.sessionRequests()
	if err := c.CatchUp(ctx); err != nil {
		t.Fatal(err)
	}
	if err := restarted.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup-3")); err != nil {
		t.Fatal(err)
	}
	if got := ov.creates(); len(got) != 4 {
		t.Errorf("a run after every chunk was sent created sessions: %v", got)
	}
	if n := ov.sessionRequests() - sent; n != 0 {
		t.Errorf("a run after every chunk was sent made %d session requests", n)
	}
	if got := len(backfillKeys(c)); got != 4 {
		t.Errorf("the record holds %d backfill entries, want 4", got)
	}
	ov.mu.Lock()
	defer ov.mu.Unlock()
	for _, r := range ov.requests {
		if r.Method == http.MethodDelete {
			t.Errorf("OpenViking saw DELETE %s %v", r.Path, r.Query)
		}
	}
}

func TestBackfillFailedTaskRetries(t *testing.T) {
	ctx := context.Background()

	t.Run("a failed task goes again as the next session", func(t *testing.T) {
		_, s3 := newFakeS3(t, backfillObjects())
		ov, client := newFakeOV(t)
		seedMemories(ov)
		ov.taskStatus = func(session string) string {
			if strings.HasSuffix(session, "-0") {
				return "failed"
			}
			return "completed"
		}
		c := newConsumer(s3, client)
		if err := c.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup")); err != nil {
			t.Fatal(err)
		}
		for _, key := range backfillKeys(c) {
			d, _ := c.Record.(*memRecord).get(key)
			ch := d.Push.Chunks[0]
			if d.Outcome != outcomeDelivered || !ch.Done || ch.Attempt != 1 || !strings.HasSuffix(ch.Session, "-1") {
				t.Errorf("%q holds %+v %+v, want delivered on attempt 1", key, d, ch)
			}
		}
		if got := len(ov.creates()); got != 8 {
			t.Errorf("%d session creates, want two for each of 4 chunks", got)
		}
	})

	t.Run("a chunk stops after five tries and a rerun goes on from the sixth", func(t *testing.T) {
		_, s3 := newFakeS3(t, backfillObjects())
		ov, client := newFakeOV(t)
		seedMemories(ov)
		ov.taskStatus = func(string) string { return "failed" }
		c := newConsumer(s3, client)
		if err := c.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup-1")); err == nil {
			t.Fatal("backfill succeeded with every task failing")
		}
		first := ov.creates()
		if len(first) != 5 || !strings.HasSuffix(first[4], "-4") {
			t.Fatalf("creates %v, want five tries of the first chunk", first)
		}
		ov.taskStatus = nil
		if err := c.Backfill(ctx, prefix, filepath.Join(t.TempDir(), "backup-2")); err != nil {
			t.Fatal(err)
		}
		if got := ov.creates()[5]; got != strings.TrimSuffix(first[4], "-4")+"-5" {
			t.Fatalf("the rerun opened %s, want the first chunk's sixth session", got)
		}
	})
}
