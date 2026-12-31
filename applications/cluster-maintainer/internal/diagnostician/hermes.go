package diagnostician

import (
	"context"
	"regexp"
	"slices"
	"strings"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/secrets"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/shown"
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
	seen := shown.By(ctx)
	part := func(text string) string {
		text = strings.Trim(text, " \t\r\n#*_")
		cleaned := clean(text)
		for _, version := range []string{text, cleaned} {
			if secrets.Found(version) || seen.CopiedIn(version) {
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

// addMessage notes an earlier message, whose evidence is lines from the logs.
func addMessage(s *shown.Text, message string) {
	s.Add(message)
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
			s.Add(line)
		}
	}
}
