// Package shown finds private text that the model was shown and repeats.
package shown

import (
	"context"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"unicode"
)

type key struct{}

// With makes text the one that the tools running under ctx add to.
func With(ctx context.Context, text *Text) context.Context {
	return context.WithValue(ctx, key{}, text)
}

// By returns what the model was shown under ctx, nil when nobody keeps it.
func By(ctx context.Context) *Text {
	text, _ := ctx.Value(key{}).(*Text)
	return text
}

const (
	copiedRun  = 5 // words in a row that make a copy
	copiedLine = 3 // words of the shortest whole line that make one
)

// Text holds the private text that the model was shown. A nil one holds nothing.
type Text struct {
	mu    sync.Mutex
	lines [][]atom
}

// Add notes one piece of text.
func (s *Text) Add(line string) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.lines = append(s.lines, readings(line)...)
}

// CopiedIn reports whether text repeats what the model was shown.
func (s *Text) CopiedIn(text string) bool {
	if s == nil {
		return false
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, reading := range readings(text) {
		at := map[string][]int{}
		for i, a := range reading {
			at[a.text] = append(at[a.text], i)
		}
		for _, line := range s.lines {
			for i, a := range line {
				for _, j := range at[a.text] {
					if copied(line, i, reading, j) {
						return true
					}
				}
			}
		}
	}
	return false
}

// copied reports whether what line and text share from i and j on is a copy. Either
// may write as one word what the other writes as several, so the higher count holds.
func copied(line []atom, i int, text []atom, j int) bool {
	n := 0
	for i+n < len(line) && j+n < len(text) && line[i+n].text == text[j+n].text {
		n++
	}
	words := max(line[i+n-1].word-line[i].word, text[j+n-1].word-text[j].word) + 1
	return words >= copiedRun || (n == len(line) && words >= copiedLine)
}

// atom is a run of letters and digits, and the number of the word it is part of.
type atom struct {
	text string
	word int
}

var (
	codepoint = regexp.MustCompile(`\\+u([0-9a-f]{4})`)
	color     = regexp.MustCompile(`(?:\x1b|\\+x1b|[\\#]033)\[[0-9;?]*[@-~]|\[[0-9]+(?:;[0-9]+)*m`)
	lineBreak = regexp.MustCompile(`\\+[nrt]`)
	joined    = regexp.MustCompile(`[\pL\pN\pM]+(?:[-_.:'’‐‑][\pL\pN\pM]+)*`)
	single    = regexp.MustCompile(`[\pL\pN\pM]+`)
	uuidLike  = regexp.MustCompile(`^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$`)
)

// readings splits text into atoms, so that no mark, color or escape hides a copy. An
// invisible character may stand inside a word or between two, so there is a reading
// for each when they differ.
func readings(text string) [][]atom {
	text = codepoint.ReplaceAllStringFunc(strings.ToLower(text), func(escape string) string {
		n, _ := strconv.ParseUint(escape[len(escape)-4:], 16, 32)
		return strings.ToLower(string(rune(n)))
	})
	text = lineBreak.ReplaceAllString(color.ReplaceAllString(text, "\u200b"), " ")
	invisible := func(as rune) string {
		return strings.Map(func(r rune) rune {
			if unicode.Is(unicode.Cf, r) {
				return as
			}
			return r
		}, text)
	}
	out := [][]atom{atoms(invisible(' '))}
	if inside := atoms(invisible(-1)); !slices.Equal(out[0], inside) {
		out = append(out, inside)
	}
	return out
}

func atoms(text string) []atom {
	var out []atom
	word := 0
	for _, token := range joined.FindAllString(text, -1) {
		for _, w := range wordsOf(token) {
			for _, a := range single.FindAllString(w, -1) {
				out = append(out, atom{a, word})
			}
			word++
		}
	}
	return out
}

// longestName is the most parts of a name such as radxa-dragon-q6a that is one word.
const longestName = 4

// wordsOf keeps an address, a time, an id or a name whole.
func wordsOf(token string) []string {
	parts := single.FindAllString(token, -1)
	noDigit := func(part string) bool { return !strings.ContainsFunc(part, unicode.IsDigit) }
	switch {
	case !slices.ContainsFunc(parts, noDigit), uuidLike.MatchString(token):
		return []string{token}
	case strings.Contains(token, ":"):
		var out []string
		for piece := range strings.SplitSeq(token, ":") {
			out = append(out, wordsOf(piece)...)
		}
		return out
	case len(parts) <= longestName:
		return []string{token}
	}
	return parts
}

// Failed notes the text of a failed request, which the model is shown too.
func Failed(ctx context.Context, err error) error {
	text := err.Error()
	if strings.HasPrefix(text, "HTTP ") {
		_, text, _ = strings.Cut(text, ": ")
	}
	By(ctx).Add(text)
	return err
}
