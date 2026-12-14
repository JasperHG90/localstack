package consumer

import (
	"bytes"
	"context"
	"crypto/md5"
	"encoding/hex"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"mime"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/minio/minio-go/v7"
	"github.com/minio/minio-go/v7/pkg/credentials"
	"github.com/nats-io/nats.go/jetstream"
	"golang.org/x/time/rate"
)

const (
	bucket    = "ov-sync"
	ovToken   = "ov-test-token"
	resources = "viking://user/jasper/resources"
	projRoot  = resources + "/projects/localstack"
)

var testMapping = Mapping{"JasperHG90/localstack/": projRoot + "/"}

// fakeS3 serves the three S3 calls the consumer makes: GET object, HEAD
// object and ListObjectsV2, path-style.
type fakeS3 struct {
	mu      sync.Mutex
	objects map[string]string
	mod     map[string]time.Time
	// hold makes a GET of holdKey send the first half of the body, then wait
	// for hold to close before it sends the rest. holdTimedOut says it waited
	// out its two seconds instead.
	holdKey      string
	hold         chan struct{}
	holdTimedOut bool
}

func newFakeS3(t *testing.T, objects map[string]string) (*fakeS3, *minio.Client) {
	t.Helper()
	f := &fakeS3{objects: map[string]string{}, mod: map[string]time.Time{}}
	for k, v := range objects {
		f.objects[k] = v
		f.mod[k] = time.Now().Add(-time.Hour)
	}
	srv := httptest.NewServer(f)
	t.Cleanup(srv.Close)
	u, _ := url.Parse(srv.URL)
	client, err := minio.New(u.Host, &minio.Options{
		Creds:  credentials.NewStaticV4("key", "secret", ""),
		Region: "us-east-1",
	})
	if err != nil {
		t.Fatal(err)
	}
	return f, client
}

func (f *fakeS3) set(key, body string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.objects[key] = body
	f.mod[key] = time.Now()
}

// etag is the object's MD5, as S3 makes it for a single-part upload.
func etag(body string) string {
	sum := md5.Sum([]byte(body))
	return hex.EncodeToString(sum[:])
}

func (f *fakeS3) del(key string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	delete(f.objects, key)
}

func (f *fakeS3) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	f.mu.Lock()
	b, key, _ := strings.Cut(strings.TrimPrefix(r.URL.Path, "/"), "/")
	if b != bucket {
		f.mu.Unlock()
		s3Error(w, http.StatusNotFound, "NoSuchBucket")
		return
	}
	if key == "" && r.URL.Query().Get("list-type") == "2" {
		f.list(w, r.URL.Query().Get("prefix"))
		f.mu.Unlock()
		return
	}
	body, ok := f.objects[key]
	mod := f.mod[key]
	var hold chan struct{}
	if key == f.holdKey {
		hold = f.hold
	}
	f.mu.Unlock()
	if !ok {
		s3Error(w, http.StatusNotFound, "NoSuchKey")
		return
	}
	w.Header().Set("Content-Length", fmt.Sprint(len(body)))
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("ETag", `"`+etag(body)+`"`)
	w.Header().Set("Last-Modified", mod.UTC().Format(http.TimeFormat))
	if r.Method == http.MethodHead {
		return
	}
	if hold == nil {
		_, _ = io.WriteString(w, body)
		return
	}
	half := len(body) / 2
	_, _ = io.WriteString(w, body[:half])
	w.(http.Flusher).Flush()
	select {
	case <-hold:
	case <-time.After(2 * time.Second):
		f.mu.Lock()
		f.holdTimedOut = true
		f.mu.Unlock()
	}
	_, _ = io.WriteString(w, body[half:])
}

func (f *fakeS3) list(w http.ResponseWriter, prefix string) {
	type content struct {
		Key          string
		LastModified string
		ETag         string
		Size         int
		StorageClass string
	}
	type result struct {
		XMLName     xml.Name `xml:"http://s3.amazonaws.com/doc/2006-03-01/ ListBucketResult"`
		Name        string
		Prefix      string
		KeyCount    int
		MaxKeys     int
		IsTruncated bool
		Contents    []content
	}
	res := result{Name: bucket, Prefix: prefix, MaxKeys: 1000}
	keys := make([]string, 0, len(f.objects))
	for k := range f.objects {
		if strings.HasPrefix(k, prefix) {
			keys = append(keys, k)
		}
	}
	sort.Strings(keys)
	for _, k := range keys {
		res.Contents = append(res.Contents, content{
			Key: k, LastModified: f.mod[k].UTC().Truncate(time.Second).Format("2006-01-02T15:04:05.000Z"), ETag: `"` + etag(f.objects[k]) + `"`,
			Size: len(f.objects[k]), StorageClass: "STANDARD",
		})
	}
	res.KeyCount = len(res.Contents)
	w.Header().Set("Content-Type", "application/xml")
	_ = xml.NewEncoder(w).Encode(res)
}

func s3Error(w http.ResponseWriter, status int, code string) {
	w.Header().Set("Content-Type", "application/xml")
	w.WriteHeader(status)
	_, _ = fmt.Fprintf(w, "<Error><Code>%s</Code><Message>%s</Message></Error>", code, code)
}

type ovRequest struct {
	Method string
	Path   string
	Query  url.Values
	Body   map[string]any
	// File and FileName are the multipart `file` field of a temp_upload.
	File     []byte
	FileName string
	// ContentLength is -1 for a chunked body.
	ContentLength int64
}

// fakeOV keeps a tree the way OpenViking does: every folder holds its own
// `.abstract.md` and `.overview.md`, a folder delete without recursive=true
// is refused with 412, fs/stat answers 200 even for a removed folder, and
// fs/ls gives each entry a modTime to the second.
//
// Add resource with `to: D/name` follows spike:ov-sync-consumer-catchup-loop/1,
// /3 and /4: it replaces whatever D/name held with what OpenViking makes of
// the file (see addedFiles), refuses a blank file with 400 and stores
// nothing, and answers a NUL-heavy file with 500 after storing its files.
//
// As OpenViking 0.5.6 does (spike:ov-sync-consumer-real-names/1), a write's
// `uri` and an add's `to` are stored under StorageURI's name, which the reply
// reports, and refused with 400 when OpenViking would refuse them. Only those
// two rename: ls, stat and DELETE take the URI as sent, so a consumer that
// asks for the raw name finds nothing. Every recursively deleted folder stays
// listed for good with no files, keeping an empty `tiles/` when an add made
// it with one.
type fakeOV struct {
	mu       sync.Mutex
	files    map[string]string
	dirs     map[string]bool
	mod      map[string]time.Time
	requests []ovRequest
	// temps holds temp_upload bodies by temp_file_id until a resource add
	// takes them.
	temps map[string][]byte
	// added are folders a resource add made.
	added map[string]bool

	// failWrites makes the next n writes to a uri, or adds to a `to`, fail
	// before anything is stored; -1 fails them all. They fail with
	// failStatus and failMessage, 500 "write refused" when unset.
	failWrites  map[string]int
	failStatus  int
	failMessage string
	// busyDeletes answers deletes of these uris with OpenViking's lock-timeout
	// 409.
	busyDeletes map[string]bool
	writeDelay  time.Duration
	// beforeWrite runs before a write lands, outside the fake's lock, so a
	// test can hold one write back. beforeAdd does the same for an add.
	beforeWrite func(uri, content string)
	beforeAdd   func(to string)
	// addDelay holds an add's answer back after its files are stored, the
	// way a slow add shows its files before it returns. The add finishes
	// even when the client hangs up.
	addDelay time.Duration
	// onTempUpload runs when a temp_upload request arrives, before its body
	// is read.
	onTempUpload func()
	// keepFolders answers a recursive folder delete with 200 but keeps the
	// folder.
	keepFolders bool
	// violations records each recursive delete of a folder that held more
	// than its two summaries.
	violations []string
	// relocate stores a write or add whose stored name is a key here under
	// the value instead, and reports that, as an OpenViking whose rule the
	// consumer did not predict would.
	relocate map[string]string

	inFlight, maxInFlight int

	// Sessions, their messages, commits and commit tasks, as OpenViking 0.5.6
	// keeps them. pushInFlight counts the session and task requests in
	// flight.
	sessions                      map[string]*fakeSession
	tasks                         map[string]*fakeTask
	pushInFlight, maxPushInFlight int
	// taskStatus is the status a commit's task reports, by session id; nil
	// completes every task.
	taskStatus func(session string) string
	// failCreates makes the next n session creates fail with 500; -1 fails
	// them all.
	failCreates int
	// sessionDelay holds every session and task request back.
	sessionDelay time.Duration
	// afterSession runs once a session request has changed the fake's state,
	// before the reply, outside the fake's lock.
	afterSession func(req ovRequest)
	// failRead answers a content/read of this uri with 500.
	failRead string
}

type fakeSession struct {
	messages []string
	commits  int
}

type fakeTask struct {
	session, status string
}

func newFakeOV(t *testing.T) (*fakeOV, *OpenViking) {
	t.Helper()
	f := &fakeOV{
		files: map[string]string{}, dirs: map[string]bool{}, mod: map[string]time.Time{},
		temps: map[string][]byte{}, added: map[string]bool{},
		failWrites: map[string]int{}, busyDeletes: map[string]bool{},
		relocate: map[string]string{},
		sessions: map[string]*fakeSession{}, tasks: map[string]*fakeTask{},
	}
	srv := httptest.NewServer(f)
	t.Cleanup(srv.Close)
	tokenFile := filepath.Join(t.TempDir(), "ov_token")
	if err := os.WriteFile(tokenFile, []byte(ovToken+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return f, &OpenViking{URL: srv.URL, TokenFile: tokenFile, HTTP: &http.Client{Timeout: 10 * time.Second}}
}

// put stores a file and the summaries OpenViking writes into every folder
// above it.
func (f *fakeOV) put(uri, content string) {
	now := time.Now()
	f.files[uri] = content
	f.mod[uri] = now
	for d := parent(uri); len(d) > len(resources); d = parent(d) {
		f.dirs[d] = true
		f.mod[d] = now
		f.files[d+"/.abstract.md"] = "abstract"
		f.files[d+"/.overview.md"] = "overview"
	}
}

func (f *fakeOV) seed(uris ...string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, u := range uris {
		f.put(u, "seeded "+u)
	}
}

// seedAdd stores what an accepted add of name with content into D/name
// leaves, as if an earlier consumer had sent it.
func (f *fakeOV) seedAdd(folder, content string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.storeAdd(folder, base(folder), []byte(content))
}

// age moves the modTime of dir and everything under it back by d.
func (f *fakeOV) age(dir string, d time.Duration) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for k, t := range f.mod {
		if k == dir || strings.HasPrefix(k, dir+"/") {
			f.mod[k] = t.Add(-d)
		}
	}
}

func (f *fakeOV) has(uri string) bool {
	f.mu.Lock()
	defer f.mu.Unlock()
	_, file := f.files[uri]
	return file || f.dirs[uri]
}

func (f *fakeOV) isFile(uri string) bool {
	f.mu.Lock()
	defer f.mu.Unlock()
	_, ok := f.files[uri]
	return ok
}

// under lists every file and folder below dir, at any depth.
func (f *fakeOV) under(dir string) []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	var out []string
	for k := range f.files {
		if strings.HasPrefix(k, dir+"/") {
			out = append(out, k)
		}
	}
	for k := range f.dirs {
		if strings.HasPrefix(k, dir+"/") {
			out = append(out, k+"/")
		}
	}
	sort.Strings(out)
	return out
}

// payload lists the files below dir at any depth, leaving out folders and
// summaries.
func (f *fakeOV) payload(dir string) []string {
	var out []string
	for _, u := range f.under(dir) {
		b := base(u)
		if !strings.HasSuffix(u, "/") && b != ".abstract.md" && b != ".overview.md" {
			out = append(out, u)
		}
	}
	return out
}

func (f *fakeOV) content(uri string) string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.files[uri]
}

func (f *fakeOV) calls(method, path string) []ovRequest {
	f.mu.Lock()
	defer f.mu.Unlock()
	var out []ovRequest
	for _, r := range f.requests {
		if r.Method == method && r.Path == path {
			out = append(out, r)
		}
	}
	return out
}

func (f *fakeOV) writesTo(uri string) int {
	n := 0
	for _, r := range f.calls(http.MethodPost, "/api/v1/content/write") {
		if r.Body["uri"] == uri {
			n++
		}
	}
	return n
}

func (f *fakeOV) addsTo(folder string) int {
	n := 0
	for _, r := range f.calls(http.MethodPost, "/api/v1/resources") {
		if r.Body["to"] == folder {
			n++
		}
	}
	return n
}

// changes lists every request that can change OpenViking: writes,
// temp_uploads, adds and deletes, by method, path and target.
func (f *fakeOV) changes() []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	var out []string
	for _, r := range f.requests {
		switch {
		case r.Path == "/api/v1/content/write":
			out = append(out, fmt.Sprint("write ", r.Body["uri"]))
		case r.Path == "/api/v1/resources/temp_upload":
			out = append(out, "temp_upload "+r.FileName)
		case r.Path == "/api/v1/resources":
			out = append(out, fmt.Sprint("add ", r.Body["to"]))
		case r.Method == http.MethodDelete:
			out = append(out, "delete "+r.Query.Get("uri")+" recursive="+r.Query.Get("recursive"))
		}
	}
	return out
}

func (f *fakeOV) peak() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.maxInFlight
}

func ovReply(w http.ResponseWriter, status int, result any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	body := map[string]any{"status": "ok", "result": result}
	if status != http.StatusOK {
		body = map[string]any{"status": "error", "result": nil, "error": map[string]any{"code": http.StatusText(status), "message": fmt.Sprint(result)}}
	}
	_ = json.NewEncoder(w).Encode(body)
}

func (f *fakeOV) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	f.mu.Lock()
	f.inFlight++
	f.maxInFlight = max(f.maxInFlight, f.inFlight)
	hook := f.onTempUpload
	f.mu.Unlock()
	defer func() {
		f.mu.Lock()
		f.inFlight--
		f.mu.Unlock()
	}()
	if hook != nil && r.URL.Path == "/api/v1/resources/temp_upload" {
		hook()
	}
	if isSessionPath(r.URL.Path) {
		f.mu.Lock()
		f.pushInFlight++
		f.maxPushInFlight = max(f.maxPushInFlight, f.pushInFlight)
		delay := f.sessionDelay
		f.mu.Unlock()
		defer func() {
			f.mu.Lock()
			f.pushInFlight--
			f.mu.Unlock()
		}()
		time.Sleep(delay)
	}

	req := ovRequest{Method: r.Method, Path: r.URL.Path, Query: r.URL.Query(), ContentLength: r.ContentLength}
	raw, _ := io.ReadAll(r.Body)
	if mt, params, err := mime.ParseMediaType(r.Header.Get("Content-Type")); err == nil && strings.HasPrefix(mt, "multipart/") {
		req.File, req.FileName = filePart(raw, params["boundary"])
	} else if len(raw) > 0 {
		_ = json.Unmarshal(raw, &req.Body)
	}
	f.mu.Lock()
	f.requests = append(f.requests, req)
	f.mu.Unlock()

	if r.Header.Get("Authorization") != "Bearer "+ovToken {
		ovReply(w, http.StatusUnauthorized, "bad token")
		return
	}
	q := req.Query
	switch {
	case r.Method == http.MethodPost && r.URL.Path == "/api/v1/content/write":
		f.write(w, req)
	case r.Method == http.MethodPost && r.URL.Path == "/api/v1/resources/temp_upload":
		f.tempUpload(w, req)
	case r.Method == http.MethodPost && r.URL.Path == "/api/v1/resources":
		f.addResource(w, req)
	case r.Method == http.MethodDelete && r.URL.Path == "/api/v1/fs":
		f.delete(w, q.Get("uri"), q.Get("recursive") == "true")
	case r.Method == http.MethodGet && r.URL.Path == "/api/v1/fs/ls":
		f.ls(w, q)
	case r.Method == http.MethodGet && r.URL.Path == "/api/v1/fs/stat":
		ovReply(w, http.StatusOK, map[string]any{"isDir": true})
	case r.Method == http.MethodGet && r.URL.Path == "/api/v1/content/read":
		f.read(w, q.Get("uri"))
	case isSessionPath(r.URL.Path):
		f.session(w, req)
	default:
		ovReply(w, http.StatusNotFound, "no route "+r.URL.Path)
	}
}

// read answers content/read with the file's text.
func (f *fakeOV) read(w http.ResponseWriter, uri string) {
	f.mu.Lock()
	content, ok := f.files[uri]
	fail := uri == f.failRead
	f.mu.Unlock()
	switch {
	case fail:
		ovReply(w, http.StatusInternalServerError, "read refused")
	case !ok:
		ovReply(w, http.StatusNotFound, "not found "+uri)
	default:
		ovReply(w, http.StatusOK, content)
	}
}

// failure takes one failure for target, if any is set.
func (f *fakeOV) failure(target string) (status int, message string, fail bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	n := f.failWrites[target]
	if n == 0 {
		return 0, "", false
	}
	if n > 0 {
		f.failWrites[target] = n - 1
	}
	status, message = f.failStatus, f.failMessage
	if status == 0 {
		status, message = http.StatusInternalServerError, "write refused"
	}
	return status, message, true
}

// stored is where OpenViking puts a write to uri or an add to it.
func (f *fakeOV) stored(uri string) (string, error) {
	s, err := StorageURI(uri)
	if err != nil {
		return "", err
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	if r, ok := f.relocate[s]; ok {
		return r, nil
	}
	return s, nil
}

func (f *fakeOV) write(w http.ResponseWriter, req ovRequest) {
	uri, _ := req.Body["uri"].(string)
	content, _ := req.Body["content"].(string)
	if status, message, fail := f.failure(uri); fail {
		ovReply(w, status, message)
		return
	}
	uri, err := f.stored(uri)
	if err != nil {
		ovReply(w, http.StatusBadRequest, "INVALID_ARGUMENT: "+err.Error())
		return
	}
	f.mu.Lock()
	delay, hook := f.writeDelay, f.beforeWrite
	f.mu.Unlock()
	if hook != nil {
		hook(uri, content)
	}
	time.Sleep(delay)
	f.mu.Lock()
	f.put(uri, content)
	f.mu.Unlock()
	ovReply(w, http.StatusOK, map[string]any{"uri": uri})
}

func filePart(raw []byte, boundary string) (data []byte, name string) {
	mr := multipart.NewReader(bytes.NewReader(raw), boundary)
	for {
		p, err := mr.NextPart()
		if err != nil {
			return nil, ""
		}
		if p.FormName() == "file" {
			data, _ = io.ReadAll(p)
			return data, p.FileName()
		}
	}
}

func (f *fakeOV) tempUpload(w http.ResponseWriter, req ovRequest) {
	if req.File == nil {
		ovReply(w, http.StatusBadRequest, "no file field")
		return
	}
	f.mu.Lock()
	id := fmt.Sprintf("upload_%d%s", len(f.requests), path.Ext(req.FileName))
	f.temps[id] = req.File
	f.mu.Unlock()
	ovReply(w, http.StatusOK, map[string]any{"temp_file_id": id})
}

// bigImage marks a test image as over OpenViking's 4096 px limit, which it
// stores as a preview, a grid and tiles instead of the image.
const bigImage = "LARGE"

// addedFiles is what OpenViking makes under `to` from a file called name, by
// type, as spikes 1 and 4 found: the image itself, or a preview, grid and
// tiles for a large one; a png for an svg; NAME.md for drawio; an unpacked
// tree for a zip; parts for a NUL-heavy binary; STEM.md for everything else,
// files without an extension included.
func addedFiles(to, name string, data []byte) map[string]string {
	ext := strings.ToLower(path.Ext(name))
	stem := strings.TrimSuffix(name, path.Ext(name))
	if stem == "" {
		stem = strings.TrimPrefix(name, ".")
	}
	conv := "converted " + name
	switch {
	case bytes.Count(data, []byte{0})*2 > len(data):
		return map[string]string{to + "/" + stem + "_1.md": conv, to + "/" + stem + "_2.md": conv}
	case ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".gif" || ext == ".webp":
		if !bytes.Contains(data, []byte(bigImage)) {
			return map[string]string{to + "/" + name: string(data)}
		}
		out := map[string]string{to + "/" + stem + "_preview.jpg": "preview", to + "/" + stem + "_grid.jpg": "grid"}
		for i := 1; i <= 3; i++ {
			out[fmt.Sprintf("%s/tiles/%s_1_3_1_%d.png", to, stem, i)] = "tile"
		}
		return out
	case ext == ".svg":
		return map[string]string{to + "/" + stem + ".png": "rendered " + name}
	case ext == ".drawio":
		return map[string]string{to + "/" + name + ".md": conv}
	case ext == ".zip":
		return map[string]string{to + "/notes/data/data.md": conv, to + "/notes/readme.md": conv}
	}
	return map[string]string{to + "/" + stem + ".md": conv}
}

// storeAdd replaces what `to` held with what OpenViking makes of the file.
func (f *fakeOV) storeAdd(to, name string, data []byte) {
	for k := range f.files {
		if strings.HasPrefix(k, to+"/") {
			delete(f.files, k)
			delete(f.mod, k)
		}
	}
	for k := range f.dirs {
		if strings.HasPrefix(k, to+"/") {
			delete(f.dirs, k)
		}
	}
	for uri, content := range addedFiles(to, name, data) {
		f.put(uri, content)
	}
	f.added[to] = true
}

func (f *fakeOV) addResource(w http.ResponseWriter, req ovRequest) {
	id, _ := req.Body["temp_file_id"].(string)
	to, _ := req.Body["to"].(string)
	name, _ := req.Body["source_name"].(string)
	f.mu.Lock()
	data, ok := f.temps[id]
	hook, delay := f.beforeAdd, f.addDelay
	f.mu.Unlock()
	if !ok || to == "" || name == "" {
		ovReply(w, http.StatusBadRequest, "bad resource add")
		return
	}
	if status, message, fail := f.failure(to); fail {
		ovReply(w, status, message)
		return
	}
	to, err := f.stored(to)
	if err != nil {
		ovReply(w, http.StatusBadRequest, "INVALID_ARGUMENT: "+err.Error())
		return
	}
	if len(bytes.TrimSpace(data)) == 0 {
		ovReply(w, http.StatusBadRequest, "INVALID_ARGUMENT: "+name+" is empty or contains only whitespace")
		return
	}
	if hook != nil {
		hook(to)
	}
	f.mu.Lock()
	delete(f.temps, id)
	f.storeAdd(to, name, data)
	f.mu.Unlock()
	time.Sleep(delay)
	if bytes.Count(data, []byte{0})*2 > len(data) {
		ovReply(w, http.StatusInternalServerError, "PROCESSING_ERROR: PostgreSQL text fields cannot contain NUL (0x00) bytes")
		return
	}
	ovReply(w, http.StatusOK, map[string]any{"status": "success", "root_uri": to})
}

func (f *fakeOV) delete(w http.ResponseWriter, uri string, recursive bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.busyDeletes[uri] {
		ovReply(w, http.StatusConflict, lockTimeout)
		return
	}
	if _, ok := f.files[uri]; ok {
		delete(f.files, uri)
		delete(f.mod, uri)
		ovReply(w, http.StatusOK, map[string]any{"uri": uri})
		return
	}
	if !f.dirs[uri] {
		ovReply(w, http.StatusNotFound, "not found "+uri)
		return
	}
	if !recursive {
		ovReply(w, http.StatusPreconditionFailed, "Cannot remove directory without --recursive")
		return
	}
	for k := range f.files {
		if strings.HasPrefix(k, uri+"/") && !isSummary(uri, k) {
			f.violations = append(f.violations, fmt.Sprintf("recursive delete of %s holding %s", uri, k))
		}
	}
	if f.keepFolders {
		ovReply(w, http.StatusOK, map[string]any{"uri": uri})
		return
	}
	for k := range f.files {
		if strings.HasPrefix(k, uri+"/") {
			delete(f.files, k)
			delete(f.mod, k)
		}
	}
	for k := range f.dirs {
		if strings.HasPrefix(k, uri+"/") && !(f.added[uri] && k == uri+"/tiles") {
			delete(f.dirs, k)
		}
	}
	ovReply(w, http.StatusOK, map[string]any{"uri": uri})
}

// ls pages like OpenViking's: at most node_limit entries (default 1000) from
// offset, with has_more beside the result. recursive=true stops three levels
// down, as the server's level_limit does.
func (f *fakeOV) ls(w http.ResponseWriter, q url.Values) {
	uri := q.Get("uri")
	hidden := q.Get("show_all_hidden") == "true"
	recursive := q.Get("recursive") == "true"
	limit, offset := 1000, 0
	if v := q.Get("node_limit"); v != "" {
		limit, _ = strconv.Atoi(v)
	}
	if v := q.Get("offset"); v != "" {
		offset, _ = strconv.Atoi(v)
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	if !f.dirs[uri] {
		ovReply(w, http.StatusNotFound, "not found "+uri)
		return
	}
	within := func(k string) bool {
		rest, ok := strings.CutPrefix(k, uri+"/")
		if !ok {
			return false
		}
		if recursive {
			return strings.Count(rest, "/") < 3
		}
		return !strings.Contains(rest, "/")
	}
	stamp := func(k string) string {
		return f.mod[k].UTC().Truncate(time.Second).Format("2006-01-02T15:04:05.000Z")
	}
	entries := []map[string]any{}
	for d := range f.dirs {
		if within(d) {
			entries = append(entries, map[string]any{"uri": d, "isDir": true, "modTime": stamp(d)})
		}
	}
	for k := range f.files {
		base := k[strings.LastIndex(k, "/")+1:]
		if within(k) && (hidden || !strings.HasPrefix(base, ".")) {
			entries = append(entries, map[string]any{"uri": k, "isDir": false, "modTime": stamp(k)})
		}
	}
	sort.Slice(entries, func(i, j int) bool { return entries[i]["uri"].(string) < entries[j]["uri"].(string) })
	entries = entries[min(offset, len(entries)):]
	more := len(entries) > limit
	entries = entries[:min(limit, len(entries))]
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]any{"status": "ok", "result": entries, "has_more": more})
}

func isSessionPath(p string) bool {
	return strings.HasPrefix(p, "/api/v1/sessions") || strings.HasPrefix(p, "/api/v1/tasks")
}

// session serves session create, read, message, commit and the commit's
// task, the way OpenViking 0.5.6 does: a create of an id that exists is a 409
// ALREADY_EXISTS, a message to a missing session creates it with the default
// policy, a commit archives the messages and starts a task, and a commit with
// no messages starts none.
func (f *fakeOV) session(w http.ResponseWriter, req ovRequest) {
	f.mu.Lock()
	status, result, hook := f.sessionLocked(req)
	f.mu.Unlock()
	if hook != nil {
		hook(req)
	}
	ovReply(w, status, result)
}

func (f *fakeOV) sessionLocked(req ovRequest) (int, any, func(ovRequest)) {
	rest := strings.TrimPrefix(req.Path, "/api/v1/")
	parts := strings.Split(rest, "/")
	switch {
	case req.Method == http.MethodPost && rest == "sessions":
		id, _ := req.Body["session_id"].(string)
		if f.failCreates != 0 {
			if f.failCreates > 0 {
				f.failCreates--
			}
			return http.StatusInternalServerError, "session create refused", nil
		}
		if _, ok := f.sessions[id]; ok {
			return http.StatusConflict, "Session '" + id + "' already exists", nil
		}
		f.sessions[id] = &fakeSession{}
		return http.StatusOK, map[string]any{"session_id": id}, f.afterSession
	case req.Method == http.MethodGet && parts[0] == "sessions" && len(parts) == 2:
		s, ok := f.sessions[parts[1]]
		if !ok {
			return http.StatusNotFound, "Session " + parts[1] + " not found", nil
		}
		return http.StatusOK, map[string]any{"session_id": parts[1], "message_count": len(s.messages), "commit_count": s.commits}, nil
	case req.Method == http.MethodPost && parts[0] == "sessions" && len(parts) == 3 && parts[2] == "messages":
		s, ok := f.sessions[parts[1]]
		if !ok {
			s = &fakeSession{}
			f.sessions[parts[1]] = s
		}
		content, _ := req.Body["content"].(string)
		s.messages = append(s.messages, content)
		return http.StatusOK, map[string]any{"session_id": parts[1], "message_count": len(s.messages)}, f.afterSession
	case req.Method == http.MethodPost && parts[0] == "sessions" && len(parts) == 3 && parts[2] == "commit":
		s, ok := f.sessions[parts[1]]
		if !ok {
			return http.StatusNotFound, "Session " + parts[1] + " not found", nil
		}
		if len(s.messages) == 0 {
			return http.StatusOK, map[string]any{"session_id": parts[1], "status": "skipped", "task_id": nil}, nil
		}
		s.commits++
		s.messages = nil
		tid := fmt.Sprintf("task-%d", len(f.tasks)+1)
		status := "completed"
		if f.taskStatus != nil {
			status = f.taskStatus(parts[1])
		}
		f.tasks[tid] = &fakeTask{session: parts[1], status: status}
		return http.StatusOK, map[string]any{"session_id": parts[1], "status": "accepted", "task_id": tid}, f.afterSession
	case req.Method == http.MethodGet && rest == "tasks":
		var out []map[string]any
		for tid, t := range f.tasks {
			if t.session == req.Query.Get("resource_id") {
				out = append(out, map[string]any{"task_id": tid, "task_type": "session_commit", "status": t.status, "resource_id": t.session})
			}
		}
		return http.StatusOK, out, nil
	case req.Method == http.MethodGet && parts[0] == "tasks" && len(parts) == 2:
		t, ok := f.tasks[parts[1]]
		if !ok {
			return http.StatusNotFound, "Task not found or expired", nil
		}
		return http.StatusOK, map[string]any{"task_id": parts[1], "status": t.status, "resource_id": t.session}, nil
	}
	return http.StatusNotFound, "no route " + req.Path, nil
}

// creates lists the session ids sent to session create, in order.
func (f *fakeOV) creates() []string {
	var out []string
	for _, r := range f.calls(http.MethodPost, "/api/v1/sessions") {
		out = append(out, fmt.Sprint(r.Body["session_id"]))
	}
	return out
}

// sessionRequests counts the session and task requests.
func (f *fakeOV) sessionRequests() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	n := 0
	for _, r := range f.requests {
		if isSessionPath(r.Path) {
			n++
		}
	}
	return n
}

// memRecord is the delivery record in memory.
type memRecord struct {
	mu sync.Mutex
	m  map[string]Delivery
	// failGets and failPuts make the next n reads or writes of a key fail;
	// -1 fails them all. gets counts the reads of each key.
	failGets, failPuts map[string]int
	gets               map[string]int
}

func newMemRecord() *memRecord {
	return &memRecord{m: map[string]Delivery{}, failGets: map[string]int{}, failPuts: map[string]int{}, gets: map[string]int{}}
}

var errRecordDown = errors.New("record unavailable")

// take uses up one of the failures set for key in fails, if any is set.
func take(fails map[string]int, key string) bool {
	n := fails[key]
	if n > 0 {
		fails[key] = n - 1
	}
	return n != 0
}

func (r *memRecord) Get(_ context.Context, key string) (Delivery, bool, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.gets[key]++
	if take(r.failGets, key) {
		return Delivery{}, false, errRecordDown
	}
	d, ok := r.m[key]
	return cloneDelivery(d), ok, nil
}

// cloneDelivery copies d's push state, so a caller holds its own copy the
// way it does after the NATS record decodes an entry.
func cloneDelivery(d Delivery) Delivery {
	if d.Push != nil {
		p := *d.Push
		p.Chunks = slices.Clone(p.Chunks)
		d.Push = &p
	}
	return d
}

func (r *memRecord) Put(_ context.Context, key string, d Delivery) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if take(r.failPuts, key) {
		return errRecordDown
	}
	r.m[key] = cloneDelivery(d)
	return nil
}

func (r *memRecord) Delete(_ context.Context, key string) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	delete(r.m, key)
	return nil
}

func (r *memRecord) Keys(_ context.Context) ([]string, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	out := make([]string, 0, len(r.m))
	for k := range r.m {
		out = append(out, k)
	}
	return out, nil
}

func (r *memRecord) get(key string) (Delivery, bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	d, ok := r.m[key]
	return cloneDelivery(d), ok
}

func (r *memRecord) set(key string, d Delivery) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.m[key] = d
}

// fakeClock is a clock a test moves by hand.
type fakeClock struct {
	mu sync.Mutex
	t  time.Time
}

func newFakeClock() *fakeClock {
	return &fakeClock{t: time.Date(2026, 12, 1, 9, 0, 0, 0, time.UTC)}
}

func (k *fakeClock) now() time.Time {
	k.mu.Lock()
	defer k.mu.Unlock()
	return k.t
}

func (k *fakeClock) advance(d time.Duration) {
	k.mu.Lock()
	defer k.mu.Unlock()
	k.t = k.t.Add(d)
}

// lockTimeout is the message OpenViking sends with a 409 when it gives up
// waiting for a folder lock.
const lockTimeout = "lock acquire timed out after 172ms"

// logBuffer collects log lines from goroutines that write while a test reads.
type logBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *logBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *logBuffer) lines(substr string) []string {
	b.mu.Lock()
	defer b.mu.Unlock()
	var out []string
	for _, line := range strings.Split(b.buf.String(), "\n") {
		if strings.Contains(line, substr) {
			out = append(out, line)
		}
	}
	return out
}

func captureLog(c *Consumer) *logBuffer {
	b := &logBuffer{}
	c.Log = slog.New(slog.NewTextHandler(b, nil))
	return b
}

func newConsumer(s3 *minio.Client, ov *OpenViking) *Consumer {
	ov.MaxInFlight = 4
	return &Consumer{
		S3:       s3,
		Bucket:   bucket,
		OV:       ov,
		Map:      testMapping,
		Pool:     4,
		Limit:    rate.NewLimiter(rate.Inf, 1),
		MaxTries: 5,
		Backoff:  Backoff(20*time.Millisecond, 100*time.Millisecond),
		AckWait:  30 * time.Second,
		Log:      slog.New(slog.NewTextHandler(io.Discard, nil)),
		Record:   newMemRecord(),
		TaskPoll: 10 * time.Millisecond,
		TaskWait: 5 * time.Second,
	}
}

func runConsumer(t *testing.T, c *Consumer, js jetstream.JetStream) {
	t.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)
	go func() { done <- c.Run(ctx, js) }()
	t.Cleanup(func() {
		cancel()
		if err := <-done; err != nil {
			t.Errorf("Run: %v", err)
		}
	})
}

func eventJSON(eventType, key string) []byte {
	entry := map[string]any{"name": key[strings.LastIndex(key, "/")+1:]}
	msg := map[string]any{"new_entry": entry}
	if eventType == "delete" {
		msg = map[string]any{"old_entry": entry}
	}
	raw, _ := json.Marshal(map[string]any{"event_type": eventType, "key": "/buckets/" + bucket + "/" + key, "message": msg})
	return raw
}

func waitFor(t *testing.T, what string, timeout time.Duration, cond func() bool) {
	t.Helper()
	deadline := time.Now().Add(timeout)
	for !cond() {
		if time.Now().After(deadline) {
			t.Fatalf("timed out waiting for %s", what)
		}
		time.Sleep(20 * time.Millisecond)
	}
}

// prodMapping is the prefix map nomad_job.ov_sync_consumer deploys
// (deployments/applications/services.tf).
var prodMapping = Mapping{
	"JasperHG90/localstack/":               resources + "/projects/localstack/",
	"JasperHG90/loop-engineering-harness/": resources + "/projects/loop-engineering-harness/",
	"JasperHG90/local/":                    resources + "/local/",
}

// readRealKeys reads the ov-sync bucket's key names, one per line, as the
// delivery record held them on 2026-12-01.
func readRealKeys(t *testing.T) []string {
	t.Helper()
	raw, err := os.ReadFile("testdata/real_keys.txt")
	if err != nil {
		t.Fatal(err)
	}
	var keys []string
	for _, line := range strings.Split(string(raw), "\n") {
		if line != "" {
			keys = append(keys, line)
		}
	}
	return keys
}

// stored is where OpenViking stores a write or add to uri, by the port the
// golden table checks.
func stored(t *testing.T, uri string) string {
	t.Helper()
	s, err := StorageURI(uri)
	if err != nil {
		t.Fatal(err)
	}
	return s
}
