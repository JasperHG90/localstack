package consumer

import (
	"encoding/json"
	"fmt"
	"os"
	"path"
	"strings"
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
//
// A key that maps to D/name gives D/name either way: the file content/write
// writes there, or, for a key isUpload picks, the folder the upload owns.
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
	return root + rest, root, true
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
}

// isJunk says whether the path below a mapped prefix is an OS file or a
// build or tool artifact. A `.DS_Store` would get a 500 from OpenViking and
// still leave files (spike:ov-sync-consumer-catchup-loop/4).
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
	return ext == ".pyc" || ext == ".pyo"
}
