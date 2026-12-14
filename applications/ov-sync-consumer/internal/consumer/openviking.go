package consumer

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"net/url"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

// OpenViking is the slice of OpenViking's HTTP API the consumer uses, per
// spike:ov-sync-consumer/7: one file per `content/write` with `wait: true`
// (never `content/batch-write`, which 404s under missing folders), deletes
// through `DELETE /api/v1/fs`, and `fs/ls` with hidden files to judge what a
// folder holds. Never `fs/stat`, which still answers 200 for a removed folder.
type OpenViking struct {
	URL string
	// TokenFile holds the Vault identity token. It is read on every request
	// because the template re-renders it without restarting the task.
	TokenFile string
	HTTP      *http.Client
	// Timeout bounds one request, UploadTimeout one temp_upload or add.
	// Zero leaves it to HTTP.
	Timeout       time.Duration
	UploadTimeout time.Duration
	// MaxInFlight bounds requests in flight across every caller, workers and
	// catch-up alike. A slot is held for one request only, never while a
	// caller waits on the consumer's tree lock, so a folder delete holding
	// that lock cannot wait on a worker that is waiting on it.
	MaxInFlight int

	slotsOnce sync.Once
	slots     chan struct{}
}

// The timeouts main gives OpenViking. An add can take minutes and OpenViking
// ignores the add's own timeout field
// (spike:ov-sync-consumer-catchup-loop/4), so only the client's bounds it.
const (
	DefaultRequestTimeout = 150 * time.Second
	DefaultUploadTimeout  = 10 * time.Minute
)

// lsPage is how many entries one fs/ls asks for; has_more says to ask again.
const lsPage = 1000

// Entry is one row of an `fs/ls` listing. ModTime is to the second.
type Entry struct {
	URI     string `json:"uri"`
	IsDir   bool   `json:"isDir"`
	ModTime string `json:"modTime"`
}

// modified is ModTime, or the zero time when ls gave none it can parse, so
// an unreadable time never counts as new.
func (e Entry) modified() time.Time {
	t, _ := time.Parse(time.RFC3339Nano, e.ModTime)
	return t
}

var errNotFound = errors.New("not found")

// errLockBusy marks OpenViking's 409 for a folder lock it gave up waiting
// for, after about 150 ms. The lock can stay held for minutes, probably by
// OpenViking's own folder summary, so the caller retries later rather than
// at once.
var errLockBusy = errors.New("openviking folder lock busy")

// errFolderLeft marks a failed cleanup of the emptied folders above a deleted
// file. An event's redelivery retries it, but catch-up cannot: it never sees a
// folder that holds only summaries.
var errFolderLeft = errors.New("emptied folder left behind")

// statusError is an answer other than 200 and 404, with its HTTP status.
type statusError struct {
	Status int
	msg    string
}

func (e *statusError) Error() string { return e.msg }

// isRefusal says OpenViking refused the request for good: a 4xx that is not
// about auth, a missing temp file, a lock or a rate limit, so sending the
// same bytes again gets the same answer.
func isRefusal(err error) bool {
	var se *statusError
	if !errors.As(err, &se) || se.Status < 400 || se.Status >= 500 {
		return false
	}
	switch se.Status {
	case http.StatusUnauthorized, http.StatusForbidden, http.StatusNotFound,
		http.StatusRequestTimeout, http.StatusConflict, http.StatusTooManyRequests:
		return false
	}
	return true
}

type envelope struct {
	Status  string          `json:"status"`
	Result  json.RawMessage `json:"result"`
	HasMore bool            `json:"has_more"`
	Error   *struct {
		Code    string `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}

func (o *OpenViking) do(ctx context.Context, method, path string, query url.Values, body any) (*envelope, error) {
	return o.doTimeout(ctx, o.Timeout, method, path, query, body)
}

func (o *OpenViking) doTimeout(ctx context.Context, timeout time.Duration, method, path string, query url.Values, body any) (*envelope, error) {
	var reader io.Reader
	contentType := ""
	if body != nil {
		raw, err := json.Marshal(body)
		if err != nil {
			return nil, err
		}
		reader = bytes.NewReader(raw)
		contentType = "application/json"
	}
	return o.call(ctx, timeout, method, path, query, contentType, reader, -1)
}

// call sends one request. length is the body's size, or -1 to let net/http
// work it out.
func (o *OpenViking) call(ctx context.Context, timeout time.Duration, method, path string, query url.Values, contentType string, body io.Reader, length int64) (*envelope, error) {
	token, err := os.ReadFile(o.TokenFile)
	if err != nil {
		return nil, fmt.Errorf("openviking token: %w", err)
	}
	u := strings.TrimSuffix(o.URL, "/") + path
	if query != nil {
		u += "?" + query.Encode()
	}
	req, err := http.NewRequestWithContext(ctx, method, u, body)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+strings.TrimSpace(string(token)))
	if contentType != "" {
		req.Header.Set("Content-Type", contentType)
	}
	if length >= 0 {
		req.ContentLength = length
	}
	status, raw, err := o.send(req, timeout)
	if err != nil {
		return nil, err
	}
	if status == http.StatusNotFound {
		return nil, errNotFound
	}
	var env envelope
	if err := json.Unmarshal(raw, &env); err != nil || status != http.StatusOK || env.Status != "ok" {
		msg := strings.TrimSpace(string(raw))
		if env.Error != nil {
			msg = env.Error.Code + ": " + env.Error.Message
			if status == http.StatusConflict && strings.Contains(env.Error.Message, "lock acquire timed out") {
				return nil, fmt.Errorf("%s %s: HTTP %d: %s: %w", method, path, status, msg, errLockBusy)
			}
		}
		return nil, &statusError{Status: status, msg: fmt.Sprintf("%s %s: HTTP %d: %s", method, path, status, msg)}
	}
	return &env, nil
}

// send makes one request inside a MaxInFlight slot and reads the whole body
// before giving the slot back. timeout starts once it has the slot.
func (o *OpenViking) send(req *http.Request, timeout time.Duration) (int, []byte, error) {
	if o.MaxInFlight > 0 {
		o.slotsOnce.Do(func() { o.slots = make(chan struct{}, o.MaxInFlight) })
		select {
		case o.slots <- struct{}{}:
		case <-req.Context().Done():
			return 0, nil, req.Context().Err()
		}
		defer func() { <-o.slots }()
	}
	if timeout > 0 {
		ctx, cancel := context.WithTimeout(req.Context(), timeout)
		defer cancel()
		req = req.WithContext(ctx)
	}
	resp, err := o.HTTP.Do(req)
	if err != nil {
		return 0, nil, err
	}
	defer func() { _ = resp.Body.Close() }()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 16<<20))
	return resp.StatusCode, raw, err
}

// Write creates or replaces one file, creating its missing parent folders,
// and returns where OpenViking stored it, from the response's `result.uri`,
// or "" when the response does not say.
func (o *OpenViking) Write(ctx context.Context, uri, content string) (string, error) {
	env, err := o.do(ctx, http.MethodPost, "/api/v1/content/write", nil, map[string]any{
		"uri":     uri,
		"content": content,
		"wait":    true,
		"timeout": 120,
	})
	if err != nil {
		return "", err
	}
	var res struct {
		URI string `json:"uri"`
	}
	_ = json.Unmarshal(env.Result, &res)
	return res.URI, nil
}

// Upload hands the size bytes of body to OpenViking as the file name and
// adds it into folder: temp_upload, then add resource with `to` set to
// folder (spike:ov-sync-consumer-binary-upload/1). OpenViking replaces what
// folder held with what it makes of the file: the file itself, or converted
// Markdown, previews and tiles (spike:ov-sync-consumer-catchup-loop/1, /4).
// body streams straight into the request, which carries its exact length.
// It returns the folder OpenViking stored the file in, from the response's
// `result.root_uri`, or "" when the response does not say.
func (o *OpenViking) Upload(ctx context.Context, folder, name string, body io.Reader, size int64) (string, error) {
	var frame bytes.Buffer
	mw := multipart.NewWriter(&frame)
	if _, err := mw.CreateFormFile("file", name); err != nil {
		return "", err
	}
	head := frame.Len()
	if err := mw.Close(); err != nil {
		return "", err
	}
	form := io.MultiReader(bytes.NewReader(frame.Bytes()[:head]), io.LimitReader(body, size), bytes.NewReader(frame.Bytes()[head:]))
	env, err := o.call(ctx, o.UploadTimeout, http.MethodPost, "/api/v1/resources/temp_upload", nil,
		mw.FormDataContentType(), form, int64(frame.Len())+size)
	if err != nil {
		return "", err
	}
	var temp struct {
		ID string `json:"temp_file_id"`
	}
	if err := json.Unmarshal(env.Result, &temp); err != nil || temp.ID == "" {
		return "", fmt.Errorf("temp_upload: no temp_file_id in %s", env.Result)
	}
	env, err = o.doTimeout(ctx, o.UploadTimeout, http.MethodPost, "/api/v1/resources", nil, map[string]any{
		"temp_file_id": temp.ID,
		"to":           folder,
		"source_name":  name,
		"wait":         true,
	})
	if err != nil {
		return "", err
	}
	var res struct {
		RootURI string `json:"root_uri"`
	}
	_ = json.Unmarshal(env.Result, &res)
	return res.RootURI, nil
}

// Delete removes uri and says whether OpenViking held it. A uri that is
// already gone counts as removed, with existed false.
func (o *OpenViking) Delete(ctx context.Context, uri string, recursive bool) (existed bool, err error) {
	q := url.Values{"uri": {uri}, "wait": {"true"}}
	if recursive {
		q.Set("recursive", "true")
	}
	_, err = o.do(ctx, http.MethodDelete, "/api/v1/fs", q, nil)
	if errors.Is(err, errNotFound) {
		return false, nil
	}
	return err == nil, err
}

// List returns what the folder uri holds directly, hidden files included,
// following has_more until the listing is complete. found is false when the
// folder does not exist. It never asks for recursive=true, which the server
// stops at three levels and caps without a way to page on.
func (o *OpenViking) List(ctx context.Context, uri string) (entries []Entry, found bool, err error) {
	for {
		q := url.Values{
			"uri":             {uri},
			"show_all_hidden": {"true"},
			"node_limit":      {strconv.Itoa(lsPage)},
			"offset":          {strconv.Itoa(len(entries))},
		}
		env, err := o.do(ctx, http.MethodGet, "/api/v1/fs/ls", q, nil)
		if errors.Is(err, errNotFound) {
			return nil, false, nil
		}
		if err != nil {
			return nil, false, err
		}
		var page []Entry
		if err := json.Unmarshal(env.Result, &page); err != nil {
			return nil, false, fmt.Errorf("ls %s: %w", uri, err)
		}
		for i := range page {
			page[i].URI = strings.TrimSuffix(page[i].URI, "/")
		}
		entries = append(entries, page...)
		if !env.HasMore || len(page) == 0 {
			return entries, true, nil
		}
	}
}

// Walk lists the folder uri and every folder under it, one level at a time.
func (o *OpenViking) Walk(ctx context.Context, uri string) ([]Entry, error) {
	var all []Entry
	for queue := []string{uri}; len(queue) > 0; queue = queue[1:] {
		entries, _, err := o.List(ctx, queue[0])
		if err != nil {
			return nil, err
		}
		for _, e := range entries {
			if e.IsDir {
				queue = append(queue, e.URI)
			}
		}
		all = append(all, entries...)
	}
	return all, nil
}

// Read returns the text OpenViking stores at uri. `raw=true` keeps the
// memory fields a plain read strips, so a copy of a memory file can be
// written back as it was.
func (o *OpenViking) Read(ctx context.Context, uri string) (string, error) {
	env, err := o.do(ctx, http.MethodGet, "/api/v1/content/read", url.Values{"uri": {uri}, "raw": {"true"}}, nil)
	if err != nil {
		return "", fmt.Errorf("read %s: %w", uri, err)
	}
	var text string
	if err := json.Unmarshal(env.Result, &text); err != nil {
		return "", fmt.Errorf("read %s: %w", uri, err)
	}
	return text, nil
}

// pushPolicy is the memory policy of every push and backfill session:
// entity memories about the files, none about a peer, and no working memory.
var pushPolicy = map[string]any{
	"self":           map[string]any{"enabled": true},
	"peer":           map[string]any{"enabled": false},
	"memory_types":   []string{"entities"},
	"working_memory": map[string]any{"enabled": false},
}

// OpenSession makes sure session id exists and says how many messages it
// holds, so a session opened before a restart takes only the messages it
// lacks. It creates the session with pushPolicy when it is missing, and
// counts a create refused because the id exists as a success. It never relies
// on a message to create the session, which would use the default policy.
func (o *OpenViking) OpenSession(ctx context.Context, id string) (messages int, err error) {
	path := "/api/v1/sessions/" + url.PathEscape(id)
	env, err := o.do(ctx, http.MethodGet, path, nil, nil)
	if errors.Is(err, errNotFound) {
		_, err = o.do(ctx, http.MethodPost, "/api/v1/sessions", nil, map[string]any{"session_id": id, "memory_policy": pushPolicy})
		if !isAlreadyExists(err) {
			return 0, err
		}
		env, err = o.do(ctx, http.MethodGet, path, nil, nil)
	}
	if err != nil {
		return 0, err
	}
	var res struct {
		Messages int `json:"message_count"`
	}
	if err := json.Unmarshal(env.Result, &res); err != nil {
		return 0, fmt.Errorf("session %s: %w", id, err)
	}
	return res.Messages, nil
}

// isAlreadyExists is OpenViking's 409 ALREADY_EXISTS for a session create.
func isAlreadyExists(err error) bool {
	var se *statusError
	return errors.As(err, &se) && se.Status == http.StatusConflict && strings.Contains(se.msg, "already exists")
}

// AddMessage adds one user message to session id.
func (o *OpenViking) AddMessage(ctx context.Context, id, content string) error {
	_, err := o.do(ctx, http.MethodPost, "/api/v1/sessions/"+url.PathEscape(id)+"/messages", nil,
		map[string]any{"role": "user", "content": content})
	return err
}

// Commit commits session id and returns the task that extracts its memories.
func (o *OpenViking) Commit(ctx context.Context, id string) (task string, err error) {
	env, err := o.do(ctx, http.MethodPost, "/api/v1/sessions/"+url.PathEscape(id)+"/commit", nil, map[string]any{})
	if err != nil {
		return "", err
	}
	var res struct {
		Task string `json:"task_id"`
	}
	_ = json.Unmarshal(env.Result, &res)
	if res.Task == "" {
		return "", fmt.Errorf("commit of session %s started no task: %s", id, env.Result)
	}
	return res.Task, nil
}

// CommitTask is the task a commit of session id started, or "" when it has
// none, so a commit whose reply was lost is not sent again.
func (o *OpenViking) CommitTask(ctx context.Context, id string) (string, error) {
	q := url.Values{"task_type": {"session_commit"}, "resource_id": {id}}
	env, err := o.do(ctx, http.MethodGet, "/api/v1/tasks", q, nil)
	if err != nil {
		return "", err
	}
	var tasks []struct {
		ID string `json:"task_id"`
	}
	if err := json.Unmarshal(env.Result, &tasks); err != nil {
		return "", fmt.Errorf("tasks of session %s: %w", id, err)
	}
	if len(tasks) == 0 {
		return "", nil
	}
	return tasks[0].ID, nil
}

// TaskStatus is the status of task id: pending, running, completed, failed,
// cancelled, or errNotFound once OpenViking has forgotten it.
func (o *OpenViking) TaskStatus(ctx context.Context, id string) (string, error) {
	env, err := o.do(ctx, http.MethodGet, "/api/v1/tasks/"+url.PathEscape(id), nil, nil)
	if err != nil {
		return "", err
	}
	var res struct {
		Status string `json:"status"`
	}
	if err := json.Unmarshal(env.Result, &res); err != nil {
		return "", fmt.Errorf("task %s: %w", id, err)
	}
	return res.Status, nil
}
