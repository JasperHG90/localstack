package diagnostician

import (
	"context"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"unicode"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
)

// trusted callers get the whole answer. Any other, Hermes above all, holds a way to
// publish and gets the cause and the next step only. A misspelled name is not here,
// so it fails to the safe side.
var trusted = []string{"operator", "orchestrator"}

// heading finds the three headings of an answer, also in the middle of a line: a log
// line can hold one, and would then pass for the next step.
var heading = regexp.MustCompile(`(?im)\b(cause|evidence|next step)s?[ \t*_]*:[*_]*|^[ \t#*_]*(cause|evidence|next step)s?[ \t*_]*$`)

const (
	noHeadings = "The diagnosis is withheld, because it did not keep the evidence apart. The operator can ask for it."
	noPart     = "withheld, because it repeats private log text or holds a secret. The operator can ask for it."
)

// reply returns what caller may have of the model's answer.
func reply(ctx context.Context, caller, answer string) string {
	if slices.Contains(trusted, caller) {
		return answer
	}
	return filtered(ctx, answer, func(part string) string { return part })
}

// filtered returns the cause and the next step of answer as clean leaves them. It
// looks for a copy before and after: cleaning can break a copied line up, and can
// join words into one.
func filtered(ctx context.Context, answer string, clean func(string) string) string {
	at := heading.FindAllStringSubmatchIndex(answer, -1)
	var names []string
	for _, m := range at {
		names = append(names, strings.ToLower(submatch(answer, m, 1)+submatch(answer, m, 2)))
	}
	if !slices.Equal(names, []string{"cause", "evidence", "next step"}) {
		return noHeadings
	}
	seen := seenBy(ctx)
	part := func(text string) string {
		text = strings.Trim(text, " \t\r\n#*_")
		cleaned := clean(text)
		for _, version := range []string{text, cleaned} {
			if secrets.Found(version) || seen.copiedIn(version) {
				return noPart
			}
		}
		return cleaned
	}
	return "Cause: " + part(answer[at[0][1]:at[1][0]]) + "\n\nNext step: " + part(answer[at[2][1]:])
}

func submatch(text string, match []int, n int) string {
	if match[2*n] < 0 {
		return ""
	}
	return text[match[2*n]:match[2*n+1]]
}

const (
	copiedRun  = 5 // words in a row that make a copy
	copiedLine = 3 // words of the shortest whole line that make one
)

// seen holds the private text that the model was shown. A nil one holds nothing.
type seen struct {
	mu    sync.Mutex
	lines [][]atom
}

func (s *seen) add(line string) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.lines = append(s.lines, readings(line)...)
}

func (s *seen) copiedIn(text string) bool {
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

// failed notes the text of a failed request, which the model is shown too.
func failed(ctx context.Context, err error) error {
	text := err.Error()
	if strings.HasPrefix(text, "HTTP ") {
		_, text, _ = strings.Cut(text, ": ")
	}
	seenBy(ctx).add(text)
	return err
}

// addMessage notes an earlier message, whose evidence is lines from the logs.
func (s *seen) addMessage(message string) {
	s.add(message)
	at := heading.FindAllStringSubmatchIndex(message, -1)
	for i, m := range at {
		if !strings.EqualFold(submatch(message, m, 1)+submatch(message, m, 2), "evidence") {
			continue
		}
		end := len(message)
		if i+1 < len(at) {
			end = at[i+1][0]
		}
		for line := range strings.Lines(message[m[1]:end]) {
			s.add(line)
		}
	}
}

func seenBy(ctx context.Context) *seen {
	if task, ok := ctx.Value(taskKey{}).(*memoryTask); ok {
		return &task.seen
	}
	return nil
}
