package consumer

// The backfill. `ov-sync-consumer backfill` sends the `.okf/` Markdown one
// prefix holds now as entity-memory sessions, once, so the memories cover
// knowledge written before push sessions began. It copies the user's memory
// tree to a local folder first and sends nothing when that copy fails. It
// reads and adds only: it deletes no resource and no memory.

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"os"
	"path"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/minio/minio-go/v7"
)

// backfillMark starts every backfill record key. A NUL byte, as in
// carryOverMark, sits under no bucket prefix, so catch-up's prune never
// drops the entry and SendPushes never reads it as a manifest.
const backfillMark = "\x00backfill/"

// backfillTries bounds the sends of one chunk in one run, as the push path
// stops after five failures.
var backfillTries = len(retryAfter) + 1

// backfillChunk is one session of the backfill. id is the start of the
// SHA-256 of its messages, so the same text always gets the same record key
// and session ids.
type backfillChunk struct {
	key, id string
	msgs    []string
}

func backfillSession(id string, attempt int) string {
	return fmt.Sprintf("backfill-%s-%d", id, attempt)
}

// Backfill sends the `.okf/` Markdown under prefix, `<owner>/<repo>/`, as
// sessions after copying the user's memory tree into backupDir, which must
// not exist yet. It sends the sessions one after another and skips each
// chunk the delivery record holds as sent.
func (c *Consumer) Backfill(ctx context.Context, prefix, backupDir string) error {
	root, ok := c.Map[prefix]
	if !ok {
		return fmt.Errorf("prefix %q is not in the prefix map", prefix)
	}
	memories, err := memoryRoot(root)
	if err != nil {
		return err
	}
	chunks, err := c.backfillChunks(ctx, prefix)
	if err != nil {
		return err
	}
	n, err := c.backupMemories(ctx, memories, backupDir)
	if err != nil {
		return fmt.Errorf("memory backup failed, nothing sent: %w", err)
	}
	c.Log.Info("memory tree copied", "from", memories, "to", backupDir, "files", n)
	for i, ch := range chunks {
		if err := c.sendBackfillChunk(ctx, ch); err != nil {
			return fmt.Errorf("chunk %d of %d, %q: %w", i+1, len(chunks), ch.key, err)
		}
	}
	c.Log.Info("backfill done", "prefix", prefix, "chunks", len(chunks))
	return nil
}

// memoryRoot is the memory folder of the user whose resources folder root
// is, `viking://user/<name>/memories`.
func memoryRoot(root string) (string, error) {
	rest, ok := strings.CutPrefix(root, "viking://user/")
	name, _, _ := strings.Cut(rest, "/")
	if !ok || name == "" {
		return "", fmt.Errorf("folder %q is not under viking://user/<name>/", root)
	}
	return "viking://user/" + name + "/memories", nil
}

// backupMemories copies every file under memories, summaries included, to
// dir/<path after viking://>, and returns how many it copied. It refuses a
// dir that exists, so a rerun never overwrites the copy taken before the
// first send, and a memories folder OpenViking does not list, since Walk
// would count that as empty.
func (c *Consumer) backupMemories(ctx context.Context, memories, dir string) (int, error) {
	if err := os.Mkdir(dir, 0o700); err != nil {
		return 0, err
	}
	if _, found, err := c.OV.List(ctx, memories); err != nil || !found {
		return 0, errors.Join(err, fmt.Errorf("memory folder %s not found", memories))
	}
	entries, err := c.OV.Walk(ctx, memories)
	if err != nil {
		return 0, err
	}
	n := 0
	for _, e := range entries {
		if e.IsDir {
			continue
		}
		rel := filepath.FromSlash(strings.TrimPrefix(e.URI, "viking://"))
		if !strings.HasPrefix(e.URI, memories+"/") || !filepath.IsLocal(rel) {
			return n, fmt.Errorf("listing of %s holds %q", memories, e.URI)
		}
		text, err := c.OV.Read(ctx, e.URI)
		if err != nil {
			return n, err
		}
		dest := filepath.Join(dir, rel)
		if err := os.MkdirAll(filepath.Dir(dest), 0o700); err != nil {
			return n, err
		}
		if err := os.WriteFile(dest, []byte(text), 0o600); err != nil {
			return n, err
		}
		n++
	}
	return n, nil
}

// backfillChunks reads the `.okf/` Markdown under prefix, leaving out
// generated index.md files as CI's push manifest does, and groups it: one
// group per top-level `.okf/` folder and one for the files directly in
// `.okf/`. Each group splits into sessions by chunkMessages, every file sent
// whole and citing its URI.
func (c *Consumer) backfillChunks(ctx context.Context, prefix string) ([]backfillChunk, error) {
	groups := map[string][]string{}
	for obj := range c.S3.ListObjects(ctx, c.Bucket, minio.ListObjectsOptions{Prefix: prefix + ".okf/", Recursive: true}) {
		if obj.Err != nil {
			return nil, fmt.Errorf("list bucket: %w", obj.Err)
		}
		rel := strings.TrimPrefix(obj.Key, prefix)
		if !strings.HasSuffix(rel, ".md") || path.Base(rel) == "index.md" {
			continue
		}
		uri, _, ok := c.Map.Resolve(obj.Key)
		if !ok {
			c.Log.Warn("backfill file maps to no OpenViking URI, left out", "key", obj.Key)
			continue
		}
		text, err := c.readText(ctx, obj.Key)
		if err != nil {
			return nil, err
		}
		group := ".okf"
		if parts := strings.Split(rel, "/"); len(parts) > 2 {
			group += "/" + parts[1]
		}
		groups[group] = append(groups[group], addedFileMessage(uri, text))
	}
	names := make([]string, 0, len(groups))
	for g := range groups {
		names = append(names, g)
	}
	sort.Strings(names)
	repo := strings.TrimSuffix(prefix, "/")
	var chunks []backfillChunk
	for _, g := range names {
		framing := fmt.Sprintf("Backfill of %s: the current text of the files in %s/.\n%s", repo, g, pushLinkLine)
		for _, msgs := range chunkMessages(framing, groups[g]) {
			sum := sha256.New()
			for _, m := range msgs {
				_, _ = io.WriteString(sum, m)
				_, _ = sum.Write([]byte{0})
			}
			id := hex.EncodeToString(sum.Sum(nil))[:16]
			chunks = append(chunks, backfillChunk{key: backfillMark + prefix + g + "/" + id, id: id, msgs: msgs})
		}
	}
	return chunks, nil
}

func (c *Consumer) readText(ctx context.Context, key string) (string, error) {
	obj, _, _, err := minio.Core{Client: c.S3}.GetObject(ctx, c.Bucket, key, minio.GetObjectOptions{})
	if err != nil {
		return "", fmt.Errorf("read %s: %w", key, err)
	}
	defer func() { _ = obj.Close() }()
	raw, err := io.ReadAll(obj)
	if err != nil {
		return "", fmt.Errorf("read %s: %w", key, err)
	}
	return string(raw), nil
}

// sendBackfillChunk sends ch unless the record holds it as sent. The entry,
// with the session id, is saved before the session gets its first message,
// so a run cut short resumes the same session. A chunk is sent once its
// commit task completes. A failed task moves the chunk to a new session, up
// to backfillTries sends in this run.
func (c *Consumer) sendBackfillChunk(ctx context.Context, ch backfillChunk) error {
	d, ok, err := c.Record.Get(ctx, ch.key)
	if err != nil {
		return fmt.Errorf("delivery record: %w", err)
	}
	if ok && d.Outcome == outcomeDelivered {
		c.Log.Info("backfill chunk already sent", "key", ch.key)
		return nil
	}
	if !ok || d.Push == nil || len(d.Push.Chunks) != 1 {
		d = Delivery{ETag: ch.id, Outcome: outcomeQueued, Push: &PushState{Chunks: []PushChunk{{Session: backfillSession(ch.id, 0)}}}}
		if err := c.Record.Put(ctx, ch.key, d); err != nil {
			return fmt.Errorf("delivery record: %w", err)
		}
	}
	session := func(attempt int) string { return backfillSession(ch.id, attempt) }
	for try := 1; !d.Push.Chunks[0].Done; try++ {
		sendErr := c.sendChunk(ctx, ch.key, session, &d, 0, ch.msgs)
		if sendErr == nil {
			break
		}
		if ctx.Err() != nil {
			return sendErr
		}
		if err := c.savePush(ctx, ch.key, d); err != nil {
			return errors.Join(sendErr, err)
		}
		if try == backfillTries {
			return sendErr
		}
		c.Log.Warn("backfill chunk send failed, trying again", "key", ch.key, "try", try, "err", sendErr)
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(c.Backoff(uint64(try))):
		}
	}
	d.Outcome = outcomeDelivered
	if err := c.savePush(ctx, ch.key, d); err != nil {
		return err
	}
	c.Log.Info("backfill chunk sent", "key", ch.key, "session", d.Push.Chunks[0].Session, "messages", len(ch.msgs))
	return nil
}
