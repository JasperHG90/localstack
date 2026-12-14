package consumer

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"reflect"
	"slices"
	"strings"
	"testing"
	"time"
)

const (
	pushSHA     = "0123456789abcdef0123456789abcdef01234567"
	pushSubject = "Record the otter relay decision"
	chunkCap    = 70 * 1024
)

var pushKey = prefix + "_state/pushes/" + pushSHA + ".json"

// pushFile is one file of a push manifest, as the openviking-sync action
// writes it.
type pushFile struct {
	Path   string `json:"path"`
	Change string `json:"change"`
	Text   string `json:"text,omitempty"`
	Diff   string `json:"diff,omitempty"`
}

func manifestJSON(t *testing.T, files []pushFile) string {
	t.Helper()
	raw, err := json.Marshal(map[string]any{"repo": "JasperHG90/localstack", "sha": pushSHA, "subject": pushSubject, "files": files})
	if err != nil {
		t.Fatal(err)
	}
	return string(raw)
}

// framingWant is the first message of every session: the neutral framing and
// the one line that asks for links.
const framingWant = "Push 0123456 to JasperHG90/localstack changed these files: " + pushSubject + "\n" +
	"Keep each memory's source file viking:// URI in the memory text as a link."

// fileMessageWant is the message a push sends for f.
func fileMessageWant(t *testing.T, f pushFile) string {
	uri := stored(t, projRoot+"/"+f.Path)
	switch f.Change {
	case "added":
		return "Added file " + uri + " (full text):\n\n" + f.Text
	case "changed":
		return "Changed file " + uri + " (unified diff):\n\n" + f.Diff
	}
	return "File " + uri + " was deleted."
}

var policyWant = map[string]any{
	"self":           map[string]any{"enabled": true},
	"peer":           map[string]any{"enabled": false},
	"memory_types":   []any{"entities"},
	"working_memory": map[string]any{"enabled": false},
}

func filler(n int, word string) string {
	return strings.Repeat(word+" ", n/(len(word)+1))
}

// shapeFiles fill three sessions: alpha, beta and gamma together, then delta
// alone because it is over the cap, then epsilon and the file with a space
// in its name.
func shapeFiles() []pushFile {
	return []pushFile{
		{Path: ".okf/components/alpha.md", Change: "added", Text: "# Alpha\n\n" + filler(30*1024, "alpha")},
		{Path: ".okf/decisions/0001-beta.md", Change: "changed", Diff: "--- a/x\n+++ b/x\n@@ -1 +1 @@\n" + filler(30*1024, "+beta")},
		{Path: ".okf/decisions/0002-gamma.md", Change: "deleted"},
		{Path: ".okf/practices/delta.md", Change: "added", Text: filler(100*1024, "delta")},
		{Path: ".okf/components/epsilon.md", Change: "changed", Diff: filler(20*1024, "-epsilon")},
		{Path: ".okf/notes/zeta notes.md", Change: "added", Text: "# Zeta\n"},
	}
}

// sessionLog is what the fake OpenViking saw for one session id, in request
// order.
type sessionLog struct {
	creates  []map[string]any
	messages []string
	commits  int
	// committedLast says the commit came after every message.
	committedLast bool
}

func sessionLogs(ov *fakeOV) (map[string]*sessionLog, []string) {
	ov.mu.Lock()
	defer ov.mu.Unlock()
	logs := map[string]*sessionLog{}
	var order []string
	get := func(id string) *sessionLog {
		if logs[id] == nil {
			logs[id] = &sessionLog{}
			order = append(order, id)
		}
		return logs[id]
	}
	for _, r := range ov.requests {
		rest, ok := strings.CutPrefix(r.Path, "/api/v1/sessions")
		if !ok || r.Method != http.MethodPost {
			continue
		}
		parts := strings.Split(strings.TrimPrefix(rest, "/"), "/")
		switch {
		case rest == "":
			l := get(fmt.Sprint(r.Body["session_id"]))
			l.creates = append(l.creates, r.Body)
		case len(parts) == 2 && parts[1] == "messages":
			l := get(parts[0])
			l.messages = append(l.messages, fmt.Sprint(r.Body["content"]))
			l.committedLast = false
			if r.Body["role"] != "user" {
				panic("message without role user")
			}
		case len(parts) == 2 && parts[1] == "commit":
			l := get(parts[0])
			l.commits++
			l.committedLast = true
		}
	}
	return logs, order
}

func TestPushSessionShape(t *testing.T) {
	ctx := context.Background()
	files := shapeFiles()
	_, s3 := newFakeS3(t, map[string]string{pushKey: manifestJSON(t, files)})
	ov, client := newFakeOV(t)
	c := newConsumer(s3, client)

	if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
		t.Fatal(err)
	}
	if n := len(ov.requests); n != 0 {
		t.Fatalf("the file worker sent %d OpenViking requests for a push, want none", n)
	}
	if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeQueued {
		t.Fatalf("record holds %+v, want the push queued", d)
	}
	if err := c.SendPushes(ctx); err != nil {
		t.Fatal(err)
	}

	logs, order := sessionLogs(ov)
	if len(order) != 3 {
		t.Fatalf("want 3 sessions, got %d: %v", len(order), order)
	}
	want := map[string]bool{}
	for _, f := range files {
		want[fileMessageWant(t, f)] = true
	}
	seen := map[string]int{}
	for i, id := range order {
		l := logs[id]
		if wantID := fmt.Sprintf("push-%s-%d-0", pushSHA, i); id != wantID {
			t.Errorf("session %d is %q, want %q", i, id, wantID)
		}
		if len(l.creates) != 1 || !reflect.DeepEqual(l.creates[0]["memory_policy"], policyWant) {
			t.Fatalf("session %s: creates %+v, want one with memory_policy %v", id, l.creates, policyWant)
		}
		if len(l.messages) < 2 || l.messages[0] != framingWant {
			t.Fatalf("session %s: first message %q, want the framing", id, l.messages[:min(1, len(l.messages))])
		}
		size := 0
		for _, m := range l.messages {
			size += len(m)
		}
		if size > chunkCap && len(l.messages) != 2 {
			t.Errorf("session %s holds %d bytes in %d messages, over the cap with more than one file", id, size, len(l.messages))
		}
		for _, m := range l.messages[1:] {
			if !want[m] {
				t.Errorf("session %s: message %.120q is not one file's whole message", id, m)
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
	if got := logs[order[1]].messages[1:]; len(got) != 1 || got[0] != fileMessageWant(t, files[3]) {
		t.Errorf("the session for the file over the cap holds %d file messages, want delta alone", len(got))
	}
	if !strings.Contains(fileMessageWant(t, files[5]), projRoot+"/.okf/notes/zeta_notes.md") {
		t.Fatalf("the file with a space is cited as %q, not by the name OpenViking stores", fileMessageWant(t, files[5]))
	}
	if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
		t.Fatalf("record holds %+v, want delivered", d)
	}
}

func TestPushSessionOnce(t *testing.T) {
	ctx := context.Background()
	files := shapeFiles()
	body := manifestJSON(t, files)

	t.Run("a redelivered event opens no second session", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		for range 2 {
			if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
				t.Fatal(err)
			}
			if err := c.SendPushes(ctx); err != nil {
				t.Fatal(err)
			}
			if err := c.CatchUp(ctx); err != nil {
				t.Fatal(err)
			}
		}
		if got := ov.creates(); len(got) != 3 || len(slices.Compact(slices.Sorted(slices.Values(got)))) != 3 {
			t.Fatalf("session creates %v, want three distinct", got)
		}
	})

	// A cancelled context stands for the consumer stopping: the request
	// landed, the reply never arrived.
	for _, stop := range []string{"create", "messages", "commit"} {
		t.Run("a restart after "+stop+" reuses the session", func(t *testing.T) {
			_, s3 := newFakeS3(t, map[string]string{pushKey: body})
			ov, client := newFakeOV(t)
			c := newConsumer(s3, client)
			if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
				t.Fatal(err)
			}
			runCtx, cancel := context.WithCancel(ctx)
			ov.afterSession = func(req ovRequest) {
				if strings.HasSuffix(req.Path, "/"+stop) || (stop == "create" && req.Path == "/api/v1/sessions") {
					if stop != "messages" || len(ov.sessionsOf(fmt.Sprintf("push-%s-0-0", pushSHA))) == 2 {
						cancel()
						time.Sleep(50 * time.Millisecond)
					}
				}
			}
			_ = c.SendPushes(runCtx)
			ov.afterSession = nil

			restarted := newConsumer(s3, client)
			restarted.Record = c.Record
			if err := restarted.SendPushes(ctx); err != nil {
				t.Fatal(err)
			}
			logs, order := sessionLogs(ov)
			if len(order) != 3 {
				t.Fatalf("want 3 sessions, got %v", order)
			}
			for _, id := range order {
				l := logs[id]
				if len(l.creates) != 1 || l.commits != 1 {
					t.Errorf("session %s: %d creates, %d commits, want one each", id, len(l.creates), l.commits)
				}
				if dup := len(l.messages) - len(slices.Compact(slices.Sorted(slices.Values(l.messages)))); dup != 0 {
					t.Errorf("session %s got %d messages twice", id, dup)
				}
				if l.messages[0] != framingWant {
					t.Errorf("session %s starts with %.80q", id, l.messages[0])
				}
			}
			if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
				t.Fatalf("record holds %+v, want delivered", d)
			}
		})
	}

	// A CI rerun overwrites the manifest with the files it retried. Its
	// sessions must not reuse an id, or the old commit task would count the
	// new content as delivered.
	rerun := []pushFile{{Path: ".okf/components/rerun.md", Change: "added", Text: "# Rerun\n\nThe otter relay moved to port 47012.\n"}}
	assertRerun := func(t *testing.T, c *Consumer, ov *fakeOV, before []string) {
		t.Helper()
		after := ov.creates()[len(before):]
		if len(after) == 0 {
			t.Fatal("the rerun's manifest opened no session")
		}
		for _, id := range after {
			if slices.Contains(before, id) {
				t.Errorf("the rerun reused session id %s", id)
			}
		}
		logs, _ := sessionLogs(ov)
		if got := logs[after[len(after)-1]].messages; !slices.Contains(got, fileMessageWant(t, rerun[0])) {
			t.Errorf("the rerun's session holds %d messages, none of them the rerun's file", len(got))
		}
		if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
			t.Fatalf("record holds %+v, want delivered", d)
		}
	}

	t.Run("a rerun after delivery gets new session ids", func(t *testing.T) {
		bucketFake, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		before := ov.creates()
		bucketFake.set(pushKey, manifestJSON(t, rerun))
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		assertRerun(t, c, ov, before)
	})

	t.Run("a rerun during a send stops it and gets new session ids", func(t *testing.T) {
		bucketFake, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		ov.afterSession = func(req ovRequest) {
			if req.Path == "/api/v1/sessions" {
				ov.afterSession = nil
				bucketFake.set(pushKey, manifestJSON(t, rerun))
				if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
					t.Error(err)
				}
			}
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		before := ov.creates()
		if len(before) != 1 {
			t.Fatalf("the first version opened %v, want it to stop after its first session", before)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		assertRerun(t, c, ov, before)
	})

	t.Run("a failed task is sent again as a new attempt", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		first := fmt.Sprintf("push-%s-1-0", pushSHA)
		ov.taskStatus = func(session string) string {
			if session == first {
				return "failed"
			}
			return "completed"
		}
		c := newConsumer(s3, client)
		clk := newFakeClock()
		c.Now = clk.now
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		d, _ := c.Record.(*memRecord).get(pushKey)
		if d.Outcome != outcomePending || d.Failures != 1 || !d.NotBefore.Equal(clk.now().Add(15*time.Minute)) {
			t.Fatalf("record holds %+v, want pending after one failure", d)
		}
		// Not due yet: nothing is sent.
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		if got := ov.creates(); len(got) != 2 {
			t.Fatalf("creates before the retry was due: %v", got)
		}
		clk.advance(15 * time.Minute)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		want := []string{
			fmt.Sprintf("push-%s-0-0", pushSHA), first,
			fmt.Sprintf("push-%s-1-1", pushSHA), fmt.Sprintf("push-%s-2-0", pushSHA),
		}
		if got := ov.creates(); !slices.Equal(got, want) {
			t.Fatalf("creates %v, want %v", got, want)
		}
		if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
			t.Fatalf("record holds %+v, want delivered", d)
		}
	})
}

// sessionsOf lists the messages session id holds now.
func (f *fakeOV) sessionsOf(id string) []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	if s, ok := f.sessions[id]; ok {
		return s.messages
	}
	return nil
}

func TestPushCatchUpAndRetry(t *testing.T) {
	ctx := context.Background()
	body := manifestJSON(t, shapeFiles()[:3])

	t.Run("catch-up sends a manifest whose event was lost", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{pushKey: body, prefix + "docs/a.md": "# a\n"})
		ov, client := newFakeOV(t)
		c := newConsumer(s3, client)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if n := ov.sessionRequests(); n != 0 {
			t.Fatalf("catch-up itself sent %d session requests", n)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		if got := ov.creates(); len(got) != 1 {
			t.Fatalf("creates %v, want one", got)
		}
		for range 2 {
			if err := c.CatchUp(ctx); err != nil {
				t.Fatal(err)
			}
		}
		if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
			t.Fatalf("catch-up left the record at %+v, want delivered", d)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		if got := ov.creates(); len(got) != 1 {
			t.Fatalf("creates %v after more passes, want one", got)
		}
	})

	t.Run("a failed send retries under pending backoff", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		ov.failCreates = 1
		c := newConsumer(s3, client)
		clk := newFakeClock()
		c.Now = clk.now
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		d, _ := c.Record.(*memRecord).get(pushKey)
		if d.Outcome != outcomePending || d.Failures != 1 {
			t.Fatalf("record holds %+v, want pending", d)
		}
		clk.advance(15*time.Minute - time.Second)
		_ = c.HandleEvent(ctx, eventJSON("create", pushKey))
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		if got := ov.creates(); len(got) != 1 {
			t.Fatalf("sent before due: creates %v", got)
		}
		clk.advance(time.Second)
		if err := c.CatchUp(ctx); err != nil {
			t.Fatal(err)
		}
		if err := c.SendPushes(ctx); err != nil {
			t.Fatal(err)
		}
		id := fmt.Sprintf("push-%s-0-0", pushSHA)
		if got := ov.creates(); !slices.Equal(got, []string{id, id}) {
			t.Fatalf("creates %v, want the refused create of %s sent again", got, id)
		}
		if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeDelivered {
			t.Fatalf("record holds %+v, want delivered", d)
		}
	})

	t.Run("a task that always fails stops after five attempts", func(t *testing.T) {
		_, s3 := newFakeS3(t, map[string]string{pushKey: body})
		ov, client := newFakeOV(t)
		ov.taskStatus = func(string) string { return "failed" }
		c := newConsumer(s3, client)
		clk := newFakeClock()
		c.Now = clk.now
		if err := c.HandleEvent(ctx, eventJSON("create", pushKey)); err != nil {
			t.Fatal(err)
		}
		for range 8 {
			if err := c.SendPushes(ctx); err != nil {
				t.Fatal(err)
			}
			clk.advance(25 * time.Hour)
			if err := c.CatchUp(ctx); err != nil {
				t.Fatal(err)
			}
		}
		if got := ov.creates(); len(got) != 5 || len(slices.Compact(slices.Clone(got))) != 5 {
			t.Fatalf("creates %v, want five distinct attempts", got)
		}
		if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome != outcomeFailed {
			t.Fatalf("record holds %+v, want failed", d)
		}
	})
}

func TestPushDoesNotBlockFiles(t *testing.T) {
	cases := []struct {
		name  string
		setup func(ov *fakeOV)
	}{
		{"slow", func(ov *fakeOV) {
			ov.sessionDelay = 200 * time.Millisecond
			ov.taskStatus = func(string) string { return "running" }
		}},
		{"failing", func(ov *fakeOV) { ov.failCreates = -1 }},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			objects := map[string]string{pushKey: manifestJSON(t, shapeFiles())}
			const n = 40
			for i := range n {
				objects[fmt.Sprintf("%sdocs/f%02d.md", prefix, i)] = fmt.Sprint(i)
			}
			_, s3 := newFakeS3(t, objects)
			ov, client := newFakeOV(t)
			tc.setup(ov)
			js, s := setupStream(t)
			c := newConsumer(s3, client)
			c.TaskWait = time.Minute
			runConsumer(t, c, js)
			ctx, cancel := context.WithCancel(context.Background())
			done := make(chan struct{})
			go func() { defer close(done); c.RunPushes(ctx) }()
			t.Cleanup(func() { cancel(); <-done })

			publish(t, js, eventJSON("create", pushKey))
			waitFor(t, "the push session to start", 5*time.Second, func() bool { return ov.sessionRequests() > 0 })
			start := time.Now()
			for i := range n {
				publish(t, js, eventJSON("create", fmt.Sprintf("%sdocs/f%02d.md", prefix, i)))
			}
			waitFor(t, "every file write", 5*time.Second, func() bool {
				return len(ov.calls(http.MethodPost, "/api/v1/content/write")) == n
			})
			// Every event, the push's own included, is acked while the push
			// is still slow or failing, so no worker waits on it.
			cons, err := s.Consumer(context.Background(), durable)
			if err != nil {
				t.Fatal(err)
			}
			waitFor(t, "every event acked", 5*time.Second, func() bool {
				info, err := cons.Info(context.Background())
				return err == nil && info.AckFloor.Stream == n+1 && info.NumAckPending == 0
			})
			if d, _ := c.Record.(*memRecord).get(pushKey); d.Outcome == outcomeDelivered {
				t.Fatalf("the push was delivered, so it did not stay slow or failing")
			}
			t.Logf("%d file writes in %v while the push was %s", n, time.Since(start), tc.name)
			ov.mu.Lock()
			peak := ov.maxPushInFlight
			ov.mu.Unlock()
			if peak > 1 {
				t.Fatalf("the push path held %d OpenViking requests at once, want at most one", peak)
			}
		})
	}
}
