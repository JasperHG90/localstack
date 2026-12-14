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
// inside it. A folder with no files is the ghost a recursive delete leaves
// (spike:ov-sync-consumer-catchup-loop/3, spike:ov-sync-consumer-real-names/1)
// and counts as gone.
//
// A key is looked for at its location: where the record says OpenViking put
// it, or else the URI Resolve predicts. Nothing a listed key maps to or is
// recorded at is deleted. Of keys that map to one URI only the owner is
// handled; the rest are recorded as collisions.
//
// A push manifest the record has not settled is queued for the push path,
// as its event would have done.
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
	byURI := map[string][]object{}
	var pushes []object
	for obj := range c.S3.ListObjects(ctx, c.Bucket, minio.ListObjectsOptions{Prefix: prefix, Recursive: true}) {
		if obj.Err != nil {
			return fmt.Errorf("list bucket: %w", obj.Err)
		}
		listed[obj.Key] = true
		if _, ok := c.Map.pushSHA(obj.Key); ok {
			pushes = append(pushes, object{key: obj.Key, etag: obj.ETag})
		}
		if uri, _, ok := c.Map.Resolve(obj.Key); ok {
			byURI[uri] = append(byURI[uri], object{key: obj.Key, etag: obj.ETag})
		}
	}

	var errs []error
	// claimed holds every URI a listed key maps to or is recorded at, and
	// whether that key is an upload. A record that cannot be read leaves a
	// recorded location unknown, so then the pass deletes nothing.
	claimed := map[string]bool{}
	for uri, objs := range byURI {
		claimed[uri] = isUpload(objs[0].key)
	}
	complete := true
	for uri, objs := range byURI {
		obj, err := c.ownerObject(ctx, uri, objs)
		if err != nil {
			errs = append(errs, err)
			complete = false
			continue
		}
		loc, err := c.location(ctx, obj.key, uri)
		if err != nil {
			errs = append(errs, err)
			complete = false
			continue
		}
		claimed[uri] = isUpload(obj.key)
		claimed[loc] = isUpload(obj.key)
		present := filled[loc]
		if !isUpload(obj.key) {
			_, present = have[loc]
		}
		if present {
			errs = append(errs, c.seed(ctx, uri, loc, obj))
		} else {
			errs = append(errs, c.skipBusy(c.repair(ctx, obj)))
		}
	}
	for _, obj := range pushes {
		errs = append(errs, c.catchUpPush(ctx, obj))
	}
	if complete {
		errs = append(errs, c.removeUnwanted(ctx, prefix, root, have, filled, claimed)...)
	}
	errs = append(errs, c.prune(ctx, prefix, listed))
	return errors.Join(errs...)
}

// ownerObject is the one of objs, the keys that map to uri, that may be sent
// there. Each other key is recorded as a collision under the lock on uri.
func (c *Consumer) ownerObject(ctx context.Context, uri string, objs []object) (object, error) {
	if len(objs) == 1 {
		return objs[0], nil
	}
	keys := make([]string, len(objs))
	for i, o := range objs {
		keys[i] = o.key
	}
	own, err := c.owner(ctx, keys)
	if err != nil {
		return object{}, err
	}
	var winner object
	var errs []error
	for _, o := range objs {
		if o.key == own {
			winner = o
			continue
		}
		errs = append(errs, c.refuse(ctx, o, uri, own))
	}
	return winner, errors.Join(errs...)
}

// refuse records obj as a collision with own at uri.
func (c *Consumer) refuse(ctx context.Context, obj object, uri, own string) error {
	defer c.keys.lock(uri)()
	d, ok, err := c.Record.Get(ctx, obj.key)
	if err != nil {
		return fmt.Errorf("delivery record %s: %w", obj.key, err)
	}
	c.markCollision(ctx, obj.key, obj.etag, uri, own, d, ok)
	return nil
}

// location is where key is looked for in OpenViking: the location its record
// entry holds, or uri, the URI Resolve predicts.
func (c *Consumer) location(ctx context.Context, key, uri string) (string, error) {
	d, ok, err := c.Record.Get(ctx, key)
	if err != nil {
		return "", fmt.Errorf("delivery record %s: %w", key, err)
	}
	if ok && d.Location != "" && d.Outcome != outcomeCollision {
		return d.Location, nil
	}
	return uri, nil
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

// seed records a present key's version as delivered at loc when the record
// has no entry for the key, which is how the first pass after the record
// arrived fills it without sending anything. Under the lock on uri, the
// key's predicted URI, it checks again that the object is unchanged and that
// OpenViking's copy is newer than the object. An older copy means an event
// for this version may still be on its way, so the key is left for that
// event. A present key whose version is pending and due, such as a failed
// update over the old version's files, or a collision whose owner left, is
// sent again.
func (c *Consumer) seed(ctx context.Context, uri, loc string, obj object) error {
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
	current, err := c.copySince(ctx, obj.key, loc, info.LastModified)
	if err != nil || !current {
		return err
	}
	c.remember(ctx, obj.key, Delivery{ETag: obj.etag, Outcome: outcomeDelivered, Location: loc})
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

// removeUnwanted deletes what no key claims. A folder that is not a claimed
// upload folder, holds no claimed URI below it and holds a file goes in one
// recursive delete. Its name never decides anything, so `.okf/` and `v1.2/`
// are folders like any other. Any other file no key claims goes on its own.
// Nothing inside a claimed upload folder is touched, a ghost holds no file so
// it is deleted only once, and summaries are never touched.
func (c *Consumer) removeUnwanted(ctx context.Context, prefix, root string, have map[string]Entry, filled map[string]bool, claimed map[string]bool) []error {
	top := strings.TrimSuffix(root, "/")
	holds := map[string]bool{}
	uploads := map[string]bool{}
	for uri, upload := range claimed {
		if upload {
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
		if _, ok := claimed[uri]; ok || stale[parent(uri)] || inUpload(uri) {
			continue
		}
		errs = append(errs, c.skipBusy(c.removeFile(ctx, prefix, root, uri)))
	}
	return errs
}

// removeStale deletes the folder dir and everything in it, unless a key that
// maps under it arrived since the listing. The tree lock keeps writes out
// from that check until the delete is done.
func (c *Consumer) removeStale(ctx context.Context, prefix, root, dir string) error {
	if err := c.Limit.Wait(ctx); err != nil {
		return err
	}
	c.tree.Lock()
	defer c.tree.Unlock()
	arrived, err := c.mapsTo(ctx, prefix, func(uri string) bool { return uri == dir || strings.HasPrefix(uri, dir+"/") })
	if err != nil || arrived {
		return err
	}
	if err := c.ovDelete(ctx, dir, true); err != nil {
		return fmt.Errorf("delete folder %s: %w", dir, err)
	}
	return c.removeEmptyFrom(ctx, parent(dir), root)
}

// removeFile deletes a file no key wants, unless a key that maps to it
// arrived since the listing.
func (c *Consumer) removeFile(ctx context.Context, prefix, root, uri string) error {
	defer c.keys.lock(uri)()
	if err := c.Limit.Wait(ctx); err != nil {
		return err
	}
	arrived, err := c.mapsTo(ctx, prefix, func(u string) bool { return u == uri })
	if err != nil || arrived {
		return err
	}
	return c.remove(ctx, uri, root)
}

// mapsTo says whether a key now under prefix maps to a URI match accepts. It
// lists the bucket rather than turning the URI back into a key, which a
// renamed name cannot be.
func (c *Consumer) mapsTo(ctx context.Context, prefix string, match func(uri string) bool) (bool, error) {
	listCtx, cancel := context.WithCancel(ctx)
	defer cancel()
	for obj := range c.S3.ListObjects(listCtx, c.Bucket, minio.ListObjectsOptions{Prefix: prefix, Recursive: true}) {
		if obj.Err != nil {
			return false, fmt.Errorf("list bucket: %w", obj.Err)
		}
		if uri, _, ok := c.Map.Resolve(obj.Key); ok && match(uri) {
			return true, nil
		}
	}
	return false, nil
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
	if _, ok := c.Map.pushSHA(key); ok {
		defer c.keys.lock(key)()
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
