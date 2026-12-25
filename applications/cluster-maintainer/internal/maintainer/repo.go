package maintainer

import (
	"archive/tar"
	"bytes"
	"cmp"
	"compress/gzip"
	"context"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/url"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"

	"go.yaml.in/yaml/v3"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
)

//go:embed components.yaml
var componentsYAML []byte

// Component is one upstream project the repository pins.
type Component struct {
	Name, Repo, Update, Why string
	Pins                    []struct{ File, Pattern string }
}

func LoadComponents() ([]Component, error) {
	var out []Component
	return out, yaml.Unmarshal(componentsYAML, &out)
}

// Repo is the one GitHub repository the maintainer works on.
type Repo struct {
	Name     string // owner/name
	API      api.API
	Archives string    // where source archives come from
	DryRun   io.Writer // when set, gets what would be filed, and nothing is filed
}

// Snapshot is the text files of main at one commit.
type Snapshot struct {
	Commit string
	Files  map[string]File
}

type File struct {
	Text string
	Exec bool
}

func (r *Repo) Snapshot(ctx context.Context) (*Snapshot, error) {
	var head struct{ SHA string }
	if err := r.API.GetJSON(ctx, "/repos/"+r.Name+"/commits/main", nil, &head); err != nil {
		return nil, err
	}
	// Another host, so it gets no token. The repository is public.
	archive := api.New(r.Archives, api.TokenClient("", "", "", r.API.Client.Timeout))
	body, err := archive.Get(ctx, "/"+r.Name+"/tar.gz/"+head.SHA, nil)
	if err != nil {
		return nil, err
	}
	unzipped, err := gzip.NewReader(bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	snapshot := &Snapshot{Commit: head.SHA, Files: map[string]File{}}
	for files := tar.NewReader(unzipped); ; {
		header, err := files.Next()
		if errors.Is(err, io.EOF) {
			return snapshot, nil
		}
		if err != nil {
			return nil, err
		}
		_, path, _ := strings.Cut(header.Name, "/")
		if header.Typeflag != tar.TypeReg || header.Size > 512<<10 {
			continue
		}
		text, err := io.ReadAll(files)
		if err != nil {
			return nil, err
		}
		if utf8.Valid(text) {
			snapshot.Files[path] = File{string(text), header.Mode&0o111 != 0}
		}
	}
}

// Pinned returns the version the repository runs. Pins that disagree are an error.
func (s *Snapshot) Pinned(c Component) (string, error) {
	version := ""
	for _, pin := range c.Pins {
		match := regexp.MustCompile(pin.Pattern).FindAllStringSubmatch(s.Files[pin.File].Text, -1)
		if len(match) == 0 {
			return "", fmt.Errorf("%s has no pin in %s any more, so components.yaml is out of date", c.Name, pin.File)
		}
		for _, m := range match {
			if version != "" && m[1] != version {
				return "", fmt.Errorf("%s is pinned at both %s and %s", c.Name, version, m[1])
			}
			version = m[1]
		}
	}
	return version, nil
}

// Move returns the pinned files with every pin of c at version.
func (s *Snapshot) Move(c Component, version string) map[string]string {
	out := map[string]string{}
	for _, pin := range c.Pins {
		text, moved := out[pin.File]
		if !moved {
			text = s.Files[pin.File].Text
		}
		spans := regexp.MustCompile(pin.Pattern).FindAllStringSubmatchIndex(text, -1)
		for _, at := range slices.Backward(spans) {
			text = text[:at[2]] + version + text[at[3]:]
		}
		out[pin.File] = text
	}
	return out
}

type Release struct {
	Version, Published, Notes string
}

// releaseTag leaves out other products' tags, such as `cli/v1.2.0`, and dates, such
// as `v2026.9.24`, which would pass for the newest version.
var releaseTag = regexp.MustCompile(`^v?(\d{1,3}(?:\.\d+)+)$`)

// Releases lists the stable releases after version, newest first.
func (r *Repo) Releases(ctx context.Context, c Component, after string) ([]Release, error) {
	var all []struct {
		TagName           string `json:"tag_name"`
		PublishedAt       string `json:"published_at"`
		Body              string
		Draft, Prerelease bool
	}
	if err := r.API.GetJSON(ctx, "/repos/"+c.Repo+"/releases", url.Values{"per_page": {"60"}}, &all); err != nil {
		return nil, err
	}
	var out []Release
	for _, release := range all {
		tag := releaseTag.FindStringSubmatch(release.TagName)
		if tag == nil || release.Draft || release.Prerelease || compareVersions(tag[1], after) <= 0 {
			continue
		}
		out = append(out, Release{tag[1], release.PublishedAt, release.Body})
	}
	slices.SortFunc(out, func(a, b Release) int { return compareVersions(b.Version, a.Version) })
	return out, nil
}

// compareVersions compares as far as the shorter one goes, so the pin `2.10`
// covers 2.10.29.
func compareVersions(a, b string) int {
	x, y := strings.Split(a, "."), strings.Split(b, ".")
	for i := range min(len(x), len(y)) {
		m, _ := strconv.Atoi(x[i])
		n, _ := strconv.Atoi(y[i])
		if m != n {
			return cmp.Compare(m, n)
		}
	}
	return 0
}

// Work is one issue or pull request.
type Work struct {
	Number                   int
	Kind, State, Title, Body string
	URL                      string
}

// Work lists issues and pull requests, newest first. Anyone can open an issue on
// a public repository, so a stranger's text is left out: it would be a way to
// give this agent orders.
func (r *Repo) Work(ctx context.Context) ([]Work, error) {
	var all []struct {
		Number             int
		State, Title, Body string
		HTMLURL            string `json:"html_url"`
		Association        string `json:"author_association"`
		User               struct{ Type string }
		PullRequest        *struct{} `json:"pull_request"`
	}
	if err := r.API.GetJSON(ctx, "/repos/"+r.Name+"/issues", url.Values{"state": {"all"}, "per_page": {"100"}}, &all); err != nil {
		return nil, err
	}
	var out []Work
	for _, item := range all {
		w := Work{item.Number, "issue", item.State, item.Title, item.Body, item.HTMLURL}
		if item.PullRequest != nil {
			w.Kind = "pull request"
		}
		if item.Association != "OWNER" && item.User.Type != "Bot" {
			w.Title, w.Body = "(opened by a stranger, not shown)", ""
		}
		out = append(out, w)
	}
	return out, nil
}

func (r *Repo) post(ctx context.Context, path string, in, out any) error {
	body, err := json.Marshal(in)
	if err != nil {
		return err
	}
	return r.API.Post(ctx, "/repos/"+r.Name+path, body, http.StatusCreated, out)
}

// changedLines shows everything between the first and the last changed line, old
// and then new.
func changedLines(path, before, after string) string {
	old, new := strings.Split(before, "\n"), strings.Split(after, "\n")
	start := 0
	for start < min(len(old), len(new)) && old[start] == new[start] {
		start++
	}
	end := 0
	for end < min(len(old), len(new))-start && old[len(old)-1-end] == new[len(new)-1-end] {
		end++
	}
	var out strings.Builder
	fmt.Fprintf(&out, "File: %s, from line %d\n", path, start+1)
	for _, line := range old[start : len(old)-end] {
		out.WriteString("- " + line + "\n")
	}
	for _, line := range new[start : len(new)-end] {
		out.WriteString("+ " + line + "\n")
	}
	return out.String()
}

// OpenIssue files an issue and returns its address.
func (r *Repo) OpenIssue(ctx context.Context, title, body string) (string, error) {
	if r.DryRun != nil {
		_, err := fmt.Fprintf(r.DryRun, "\n=== DRY RUN: would file an issue\nTitle: %s\n\n%s\n=== END\n", title, body)
		return "dry run, nothing filed", err
	}
	var out struct {
		HTMLURL string `json:"html_url"`
	}
	err := r.post(ctx, "/issues", map[string]any{"title": title, "body": body}, &out)
	return out.HTMLURL, err
}

// OpenPR commits files on a new branch from the snapshot and opens a draft pull
// request. An existing branch means the change was proposed before, and stays.
func (r *Repo) OpenPR(ctx context.Context, s *Snapshot, branch, title, body string, files map[string]string) (string, error) {
	if r.DryRun != nil {
		var changes strings.Builder
		for _, path := range slices.Sorted(maps.Keys(files)) {
			changes.WriteString(changedLines(path, s.Files[path].Text, files[path]))
		}
		_, err := fmt.Fprintf(r.DryRun, "\n=== DRY RUN: would open a draft pull request from %s\nTitle: %s\n\n%s\n\n%s=== END\n", branch, title, body, &changes)
		return "dry run, nothing opened", err
	}
	type entry struct {
		Path    string `json:"path"`
		Mode    string `json:"mode"`
		Type    string `json:"type"`
		Content string `json:"content"`
	}
	var entries []entry
	for path, text := range files {
		mode := "100644"
		if s.Files[path].Exec {
			mode = "100755"
		}
		entries = append(entries, entry{path, mode, "blob", text})
	}
	var tree, commit struct{ SHA string }
	if err := r.post(ctx, "/git/trees", map[string]any{"base_tree": s.Commit, "tree": entries}, &tree); err != nil {
		return "", err
	}
	if err := r.post(ctx, "/git/commits", map[string]any{"message": title, "tree": tree.SHA, "parents": []string{s.Commit}}, &commit); err != nil {
		return "", err
	}
	if err := r.post(ctx, "/git/refs", map[string]any{"ref": "refs/heads/" + branch, "sha": commit.SHA}, nil); err != nil {
		return "", fmt.Errorf("branch %s: %w (if it exists, this was proposed before)", branch, err)
	}
	var out struct {
		HTMLURL string `json:"html_url"`
	}
	err := r.post(ctx, "/pulls", map[string]any{"title": title, "body": body, "head": branch, "base": "main", "draft": true}, &out)
	return out.HTMLURL, err
}
