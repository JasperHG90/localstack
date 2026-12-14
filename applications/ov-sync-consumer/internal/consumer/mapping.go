package consumer

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path"
	"regexp"
	"sort"
	"strings"
	"unicode"
)

// Mapping maps a bucket prefix `<owner>/<repo>/` to the OpenViking folder its
// files land in, `viking://user/jasper/resources/projects/<repo>/`. A key under
// no mapped prefix is skipped.
type Mapping map[string]string

// LoadMapping reads a JSON object of prefix to folder URI.
func LoadMapping(path string) (Mapping, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var in map[string]string
	if err := json.Unmarshal(raw, &in); err != nil {
		return nil, fmt.Errorf("%s: %w", path, err)
	}
	m := Mapping{}
	for prefix, root := range in {
		parts := strings.Split(strings.TrimSuffix(prefix, "/"), "/")
		if len(parts) != 2 || parts[0] == "" || parts[1] == "" {
			return nil, fmt.Errorf("prefix %q is not <owner>/<repo>/", prefix)
		}
		if !strings.HasPrefix(root, "viking://") {
			return nil, fmt.Errorf("folder %q for %q is not a viking:// URI", root, prefix)
		}
		m[parts[0]+"/"+parts[1]+"/"] = strings.TrimSuffix(root, "/") + "/"
	}
	if len(m) == 0 {
		return nil, fmt.Errorf("%s maps no prefix", path)
	}
	return m, nil
}

// Resolve returns the OpenViking URI for an object key and the mapped folder
// it sits under. ok is false for an unmapped prefix, a folder marker, junk,
// and anything under `<owner>/<repo>/_state/`, which CI writes for itself.
// A push manifest under `_state/pushes/` goes to the push path instead (see
// pushSHA).
//
// The URI is where OpenViking stores the key, after StorageURI, so every
// write, upload, listing, delete and lock uses the name OpenViking holds. A
// key that maps to D/name gives D/name either way: the file content/write
// writes there, or, for a key isUpload picks, the folder the upload owns.
// A key OpenViking would refuse keeps its raw URI, so the send is refused and
// recorded that way.
func (m Mapping) Resolve(key string) (uri, root string, ok bool) {
	parts := strings.SplitN(key, "/", 3)
	if len(parts) != 3 {
		return "", "", false
	}
	root, ok = m[parts[0]+"/"+parts[1]+"/"]
	rest := parts[2]
	if !ok || rest == "" || strings.HasSuffix(rest, "/") || rest == "_state" || strings.HasPrefix(rest, "_state/") || isJunk(rest) {
		return "", "", false
	}
	uri = root + rest
	if stored, err := StorageURI(uri); err == nil {
		uri = stored
	}
	return uri, root, true
}

// pushManifestName is the name of a push manifest below a mapped prefix,
// named for its commit's full SHA-1 or SHA-256.
var pushManifestName = regexp.MustCompile(`^_state/pushes/([0-9a-f]{40}|[0-9a-f]{64})\.json$`)

// pushSHA returns the commit of a push manifest key, which the push path
// sends instead of Resolve's file path. ok is false for any other key.
func (m Mapping) pushSHA(key string) (sha string, ok bool) {
	parts := strings.SplitN(key, "/", 3)
	if len(parts) != 3 {
		return "", false
	}
	if _, mapped := m[parts[0]+"/"+parts[1]+"/"]; !mapped {
		return "", false
	}
	match := pushManifestName.FindStringSubmatch(parts[2])
	if match == nil {
		return "", false
	}
	return match[1], true
}

// prefixOf is the `<owner>/<repo>/` a key sits under.
func prefixOf(key string) string {
	parts := strings.SplitN(key, "/", 3)
	if len(parts) < 3 {
		return ""
	}
	return parts[0] + "/" + parts[1] + "/"
}

// errUnsafeURI is a URI OpenViking 0.5.6 refuses to store.
var errUnsafeURI = errors.New("openviking refuses this uri")

// vikingScopes are the scopes OpenViking's VikingURI parser accepts.
var vikingScopes = map[string]bool{
	"resources": true, "user": true, "agent": true, "system": true,
	"session": true, "temp": true, "queue": true, "upload": true, "~": true,
}

// StorageURI is where OpenViking 0.5.6 stores a file written to uri, ported
// from normalize_storage_target_uri (openviking/utils/path_safety.py:45-73)
// and VikingURI.sanitize_segment (openviking_cli/utils/uri.py:254-290). Both
// content/write's `uri` and add resource's `to` go through it, but fs/ls,
// fs/stat and DELETE take a URI as sent
// (spike:ov-sync-consumer-real-names/1). testdata/sanitize_golden.json,
// made by OpenViking's own function, checks this port.
//
// The whole URI loses surrounding whitespace and trailing slashes. A path
// segment holding whitespace, by Python's str.isspace, goes through
// sanitizeSegment; any other segment stays byte for byte. A URI holding `?`,
// a backslash, a `..` segment or a percent-encoded separator is refused.
func StorageURI(uri string) (string, error) {
	const scheme = "viking://"
	u := strings.TrimFunc(uri, isPySpace)
	p, ok := strings.CutPrefix(u, scheme)
	if !ok {
		return "", fmt.Errorf("%w: %q has no viking:// scheme", errUnsafeURI, uri)
	}
	if strings.Trim(p, "/") != "" && !vikingScopes[strings.Split(p, "/")[0]] {
		return "", fmt.Errorf("%w: %q has an unknown scope", errUnsafeURI, uri)
	}
	u = strings.TrimRight(u, "/")
	p = u[len(scheme):]
	if strings.Contains(u, "?") {
		return "", fmt.Errorf("%w: %q holds ?", errUnsafeURI, uri)
	}
	if p == "" {
		return u, nil
	}
	if err := checkRelative(p); err != nil {
		return "", fmt.Errorf("%w: %q: %v", errUnsafeURI, uri, err)
	}
	segs := strings.Split(p, "/")
	for i, seg := range segs {
		if strings.IndexFunc(seg, isPySpace) >= 0 {
			segs[i] = sanitizeSegment(seg)
		}
	}
	return scheme + strings.Join(segs, "/"), nil
}

// checkRelative is sanitize_relative_viking_path's refusals, for a path that
// must come back unchanged: no leading separator, no drive letter, no `..`
// segment, no percent-encoded separator or dot segment, and no backslash,
// which it would rewrite to a slash.
func checkRelative(p string) error {
	if strings.HasPrefix(p, "/") || strings.HasPrefix(p, `\`) {
		return errors.New("absolute path")
	}
	if len(p) >= 2 && p[1] == ':' && (p[0] >= 'a' && p[0] <= 'z' || p[0] >= 'A' && p[0] <= 'Z') {
		return errors.New("drive letter")
	}
	for _, seg := range strings.FieldsFunc(p, func(r rune) bool { return r == '/' || r == '\\' }) {
		if seg == ".." {
			return errors.New("parent segment")
		}
		if decoded, changed := percentDecode(seg); changed &&
			(decoded == "." || decoded == ".." || strings.ContainsAny(decoded, `/\`)) {
			return errors.New("encoded separator")
		}
	}
	if strings.Contains(p, `\`) {
		return errors.New("backslash")
	}
	return nil
}

// percentDecode decodes each valid %XX in s, leaving any other % as it is,
// the way Python's urllib.parse.unquote does for the checks above.
func percentDecode(s string) (string, bool) {
	var b strings.Builder
	changed := false
	for i := 0; i < len(s); i++ {
		if s[i] == '%' && i+2 < len(s) && isHex(s[i+1]) && isHex(s[i+2]) {
			b.WriteByte(unhex(s[i+1])<<4 | unhex(s[i+2]))
			i += 2
			changed = true
			continue
		}
		b.WriteByte(s[i])
	}
	return b.String(), changed
}

func isHex(c byte) bool {
	return c >= '0' && c <= '9' || c >= 'a' && c <= 'f' || c >= 'A' && c <= 'F'
}

func unhex(c byte) byte {
	switch {
	case c >= 'a':
		return c - 'a' + 10
	case c >= 'A':
		return c - 'A' + 10
	}
	return c - '0'
}

// isPySpace is Python's str.isspace: Go's Unicode White_Space plus the four
// information separators U+001C to U+001F, which Python counts and Go does
// not.
func isPySpace(r rune) bool {
	return unicode.IsSpace(r) || r >= 0x1c && r <= 0x1f
}

// keepRune is the class sanitize_segment keeps: Python's `\w`, `-`, `.`,
// and the script ranges it names. Anything else becomes `_`. `\w` comes
// from pyWord, generated from the image's Python, because Go's own letter
// tables follow a newer Unicode than OpenViking's Python does.
func keepRune(r rune) bool {
	switch {
	case r == '-' || r == '.' || isPyWord(r):
		return true
	case r >= 0x80 && r <= 0x2af, r >= 0x400 && r <= 0x52f, r >= 0x600 && r <= 0x77f,
		r >= 0x4e00 && r <= 0x9fff, r >= 0x3040 && r <= 0x30ff, r >= 0xac00 && r <= 0xd7af,
		r >= 0x3400 && r <= 0x4dbf, r >= 0x20000 && r <= 0x2a6df:
		return true
	}
	return false
}

// isPyWord says whether pyWord holds r.
func isPyWord(r rune) bool {
	i := sort.Search(len(pyWord), func(i int) bool { return pyWord[i][1] >= r })
	return i < len(pyWord) && pyWord[i][0] <= r
}

// windowsDevices are the Win32 device names sanitize_segment defuses with a
// leading `_`.
var windowsDevices = map[string]bool{"CON": true, "PRN": true, "AUX": true, "NUL": true}

func init() {
	for i := '1'; i <= '9'; i++ {
		windowsDevices["COM"+string(i)] = true
		windowsDevices["LPT"+string(i)] = true
	}
}

// maxSegment is sanitize_segment's cut, in code points. It adds no hash, so
// the cut can drop an extension.
const maxSegment = 50

// sanitizeSegment is VikingURI.sanitize_segment: characters keepRune refuses
// become `_`, runs of `_` merge into one, `_` and `.` go from both ends, the
// result is cut to 50 code points, a Win32 device stem gets a leading `_`,
// and an empty result is `unnamed`.
func sanitizeSegment(seg string) string {
	var out []rune
	for _, r := range seg {
		if !keepRune(r) {
			r = '_'
		}
		if r == '_' && len(out) > 0 && out[len(out)-1] == '_' {
			continue
		}
		out = append(out, r)
	}
	s := strings.Trim(string(out), "_.")
	if r := []rune(s); len(r) > maxSegment {
		s = string(r[:maxSegment])
	}
	stem, _, _ := strings.Cut(s, ".")
	if windowsDevices[strings.ToUpper(strings.TrimRight(stem, " ."))] {
		s = "_" + s
	}
	if s == "" {
		return "unnamed"
	}
	return s
}

// isUpload says whether key is uploaded rather than written, by its
// extension alone, so Apply and catch-up always agree on where it lives.
// content/write creates only these types
// (spike:ov-sync-consumer-catchup-loop/1).
func isUpload(key string) bool {
	switch strings.ToLower(path.Ext(key)) {
	case ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".py", ".js", ".ts":
		return false
	}
	return true
}

// junkDirs are tool and build folders whose contents are never sent.
var junkDirs = map[string]bool{
	"__pycache__": true, ".pytest_cache": true, ".mypy_cache": true, ".ruff_cache": true,
	"node_modules": true, ".venv": true, ".git": true,
	".claude": true, ".terraform": true,
}

// isJunk says whether the path below a mapped prefix is an OS file, a build
// or tool artifact, or a log. A `.DS_Store` would get a 500 from OpenViking
// and still leave files (spike:ov-sync-consumer-catchup-loop/4). `.claude/`,
// `.terraform/`, `*.jsonl` and `*.log` never go (operator, 2026-12-01).
func isJunk(rest string) bool {
	parts := strings.Split(rest, "/")
	for _, dir := range parts[:len(parts)-1] {
		if junkDirs[dir] {
			return true
		}
	}
	name := parts[len(parts)-1]
	switch {
	case name == ".DS_Store", strings.HasPrefix(name, "._"),
		strings.EqualFold(name, "Thumbs.db"), strings.EqualFold(name, "desktop.ini"):
		return true
	}
	ext := strings.ToLower(path.Ext(name))
	switch ext {
	case ".pyc", ".pyo", ".jsonl", ".log":
		return true
	}
	return false
}
