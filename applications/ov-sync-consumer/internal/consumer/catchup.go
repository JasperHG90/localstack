package consumer

import (
	"context"
	"errors"
	"fmt"
	"sort"
	"strings"
	"time"

	"github.com/minio/minio-go/v7"
)

// CatchUp compares each mapped prefix with its OpenViking folder and repairs
// what lost events left behind: it sends a key OpenViking does not hold,
// unless the delivery record already holds that version, and deletes what no
// key wants. It compares which keys are present, not their content, so a
// lost update to a key both sides hold waits for the next event on it.
//
// A key routed to upload owns its folder D/name, not what is in it. The key
// is present when D/name holds a file at any depth, and catch-up never looks
// inside it. A D/name with no files is the ghost a recursive delete leaves
// (spike:ov-sync-consumer-catchup-loop/3) and counts as gone.
func (c *Consumer) CatchUp(ctx context.Context) error {
	var errs []error
	for prefix, root := range c.Map {
		if err := c.catchUpPrefix(ctx, prefix, root); err != nil {
			errs = append(errs, fmt.Errorf("%s: %w", prefix, err))
		}
	}
	return errors.Join(errs...)
}

// object is one bucket key a catch-up pass listed.
type object struct {
	key, etag string
}

func (c *Consumer) catchUpPrefix(ctx context.Context, prefix, root string) error {
	top := strings.TrimSuffix(root, "/")
	// OpenViking before the bucket: the object behind any file this walk
	// finds is already in the bucket listing that follows.
	entries, err := c.OV.Walk(ctx, top)
	if err != nil {
		return err
	}
	have := files(entries)
	filled := map[string]bool{}
	for uri := range have {
		for d := parent(uri); len(d) > len(top); d = parent(d) {
			filled[d] = true
		}
	}

	listed := map[string]bool{}
	want := map[string]object{}
	for obj := range c.S3.ListObjects(ctx, c.Bucket, minio.ListObjectsOptions{Prefix: prefix, Recursive: true}) {
		if obj.Err != nil {
			return fmt.Errorf("list bucket: %w", obj.Err)
		}
		listed[obj.Key] = true
		if uri, _, ok := c.Map.Resolve(obj.Key); ok {
			want[uri] = object{key: obj.Key, etag: obj.ETag}
		}
	}

	var errs []error
	for uri, obj := range want {
		present := filled[uri]
		if !isUpload(obj.key) {
			_, present = have[uri]
		}
		if present {
			errs = append(errs, c.seed(ctx, uri, obj))
		} else {
			errs = append(errs, c.skipBusy(c.repair(ctx, obj)))
		}
	}
	errs = append(errs, c.removeUnwanted(ctx, prefix, root, have, filled, want)...)
	errs = append(errs, c.prune(ctx, prefix, listed))
	return errors.Join(errs...)
}

// repair sends a key OpenViking does not hold, unless the record has
// settled its version: delivered, refused, failed, skipped, or pending and
// not yet due. Apply checks the record again under the key lock and records
// a failed send as pending, which ends the pass for this key.
func (c *Consumer) repair(ctx context.Context, obj object) error {
	done, ok, err := c.Record.Get(ctx, obj.key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", obj.key, err)
	}
	if ok && done.settled(obj.etag, c.now()) {
		return nil
	}
	if err := c.Apply(ctx, obj.key); !errors.Is(err, errDeferred) {
		return err
	}
	return nil
}

// seed records a present key's version as delivered when the record has no
// entry for the key, which is how the first pass after the record arrived
// fills it without sending anything. Under the key lock it checks again that
// the object is unchanged and that OpenViking's copy is newer than the
// object. An older copy means an event for this version may still be on its
// way, so the key is left for that event. A present key whose version is
// pending and due, such as a failed update over the old version's files, is
// sent again.
func (c *Consumer) seed(ctx context.Context, uri string, obj object) error {
	done, ok, err := c.Record.Get(ctx, obj.key)
	if err != nil {
		return err
	}
	if ok {
		if done.ETag == obj.etag && !done.settled(obj.etag, c.now()) {
			return c.repair(ctx, obj)
		}
		return nil
	}
	defer c.keys.lock(uri)()
	if _, ok, err := c.Record.Get(ctx, obj.key); ok || err != nil {
		return err
	}
	info, err := c.S3.StatObject(ctx, c.Bucket, obj.key, minio.StatObjectOptions{})
	if isNoSuchKey(err) {
		return nil
	}
	if err != nil {
		return fmt.Errorf("stat %s: %w", obj.key, err)
	}
	if info.ETag != obj.etag {
		return nil
	}
	current, err := c.copySince(ctx, obj.key, uri, info.LastModified)
	if err != nil || !current {
		return err
	}
	c.remember(ctx, obj.key, Delivery{ETag: obj.etag, Outcome: outcomeDelivered})
	return nil
}

// copySince says whether OpenViking's copy of key at uri was made in a later
// second than t. ls gives times to the second, so a copy from the same second
// could be the version before t and does not count.
func (c *Consumer) copySince(ctx context.Context, key, uri string, t time.Time) (bool, error) {
	after := t.Truncate(time.Second)
	if isUpload(key) {
		newest, err := c.newestFile(ctx, uri)
		return newest.After(after), err
	}
	entries, _, err := c.OV.List(ctx, parent(uri))
	if err != nil {
		return false, err
	}
	for _, e := range entries {
		if e.URI == uri && !e.IsDir {
			return e.modified().After(after), nil
		}
	}
	return false, nil
}

// removeUnwanted deletes what no key wants. A folder that is not a wanted
// upload folder, holds no wanted URI below it and holds a file goes in one
// recursive delete. Its name never decides anything, so `.okf/` and `v1.2/`
// are folders like any other. Any other file no key wants goes on its own.
// Nothing inside a wanted upload folder is touched, a ghost holds no file so
// it is deleted only once, and summaries are never touched.
func (c *Consumer) removeUnwanted(ctx context.Context, prefix, root string, have map[string]Entry, filled map[string]bool, want map[string]object) []error {
	top := strings.TrimSuffix(root, "/")
	holds := map[string]bool{}
	uploads := map[string]bool{}
	for uri, obj := range want {
		if isUpload(obj.key) {
			uploads[uri] = true
			holds[uri] = true
		}
		for d := parent(uri); len(d) > len(top); d = parent(d) {
			holds[d] = true
		}
	}
	inUpload := func(uri string) bool {
		for d := parent(uri); len(d) > len(top); d = parent(d) {
			if uploads[d] {
				return true
			}
		}
		return false
	}
	stale := map[string]bool{}
	for d := range filled {
		if !holds[d] && !inUpload(d) {
			stale[d] = true
		}
	}

	var errs []error
	var folders []string
	for d := range stale {
		if !stale[parent(d)] {
			folders = append(folders, d)
		}
	}
	sort.Strings(folders)
	for _, d := range folders {
		errs = append(errs, c.skipBusy(c.removeStale(ctx, prefix, root, d)))
	}
	for uri := range have {
		if _, ok := want[uri]; ok || stale[parent(uri)] || inUpload(uri) {
			continue
		}
		errs = append(errs, c.skipBusy(c.removeFile(ctx, prefix, root, uri)))
	}
	return errs
}

// removeStale deletes the folder dir and everything in it, unless a key under
// it arrived since the listing. The tree lock keeps writes out from that
// check until the delete is done.
func (c *Consumer) removeStale(ctx context.Context, prefix, root, dir string) error {
	if err := c.Limit.Wait(ctx); err != nil {
		return err
	}
	c.tree.Lock()
	defer c.tree.Unlock()
	keyPrefix := prefix + strings.TrimPrefix(dir, root)
	listCtx, cancel := context.WithCancel(ctx)
	defer cancel()
	for obj := range c.S3.ListObjects(listCtx, c.Bucket, minio.ListObjectsOptions{Prefix: keyPrefix, Recursive: true}) {
		if obj.Err != nil {
			return fmt.Errorf("list bucket: %w", obj.Err)
		}
		if obj.Key != keyPrefix && !strings.HasPrefix(obj.Key, keyPrefix+"/") {
			continue
		}
		if _, _, ok := c.Map.Resolve(obj.Key); ok {
			return nil
		}
	}
	if err := c.OV.Delete(ctx, dir, true); err != nil {
		return fmt.Errorf("delete folder %s: %w", dir, err)
	}
	return c.removeEmptyFrom(ctx, parent(dir), root)
}

// removeFile deletes a file no key wants, unless the key that maps to it
// arrived since the listing.
func (c *Consumer) removeFile(ctx context.Context, prefix, root, uri string) error {
	defer c.keys.lock(uri)()
	if err := c.Limit.Wait(ctx); err != nil {
		return err
	}
	key := prefix + strings.TrimPrefix(uri, root)
	if _, _, ok := c.Map.Resolve(key); ok {
		_, err := c.S3.StatObject(ctx, c.Bucket, key, minio.StatObjectOptions{})
		if err == nil {
			return nil
		}
		if !isNoSuchKey(err) {
			return fmt.Errorf("stat %s: %w", key, err)
		}
	}
	return c.remove(ctx, uri, root)
}

// prune drops the record entries of keys under prefix that the bucket no
// longer holds, each checked again under its key lock, so a key deleted
// while its event was lost and later put back with the same bytes is sent
// again.
func (c *Consumer) prune(ctx context.Context, prefix string, listed map[string]bool) error {
	keys, err := c.Record.Keys(ctx)
	if err != nil {
		return fmt.Errorf("delivery record: %w", err)
	}
	var errs []error
	for _, key := range keys {
		if strings.HasPrefix(key, prefix) && !listed[key] {
			errs = append(errs, c.forget(ctx, key))
		}
	}
	return errors.Join(errs...)
}

func (c *Consumer) forget(ctx context.Context, key string) error {
	if uri, _, ok := c.Map.Resolve(key); ok {
		defer c.keys.lock(uri)()
	}
	_, err := c.S3.StatObject(ctx, c.Bucket, key, minio.StatObjectOptions{})
	if err == nil {
		return nil
	}
	if !isNoSuchKey(err) {
		return fmt.Errorf("stat %s: %w", key, err)
	}
	return c.Record.Delete(ctx, key)
}

// skipBusy logs a folder lock conflict and drops it, since the next pass
// tries again. A conflict on folder cleanup stays an error: the next pass
// would not see that folder.
func (c *Consumer) skipBusy(err error) error {
	if errors.Is(err, errLockBusy) && !errors.Is(err, errFolderLeft) {
		c.Log.Info("folder busy, catch-up retries next pass", "err", err)
		return nil
	}
	return err
}

// files picks the files out of a listing, leaving out folders and
// OpenViking's own summaries. An entry counts as a folder when ls says so or
// when another entry sits under it.
func files(entries []Entry) map[string]Entry {
	dirs := map[string]bool{}
	for _, e := range entries {
		if e.IsDir {
			dirs[e.URI] = true
		}
		dirs[parent(e.URI)] = true
	}
	out := map[string]Entry{}
	for _, e := range entries {
		if !dirs[e.URI] && !isSummary(parent(e.URI), e.URI) {
			out[e.URI] = e
		}
	}
	return out
}
