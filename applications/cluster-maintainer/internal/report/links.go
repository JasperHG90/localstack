package report

import (
	"regexp"
	"strings"
)

var (
	// The target of a Markdown link may hold one pair of parentheses.
	markdownLink = regexp.MustCompile(`!?\[([^\[\]]*)\]\((?:[^()]|\([^()]*\))*\)`)
	bareLink     = regexp.MustCompile(`(?i)<?[a-z][a-z0-9+.-]*://[^\s<>]*>?`)
)

// WithoutLinks keeps the words of a link and drops its target, because Hermes makes
// every link one that can be clicked. It goes on until nothing changes: taking one
// link out can make another.
func WithoutLinks(text string) string {
	for {
		next := markdownLink.ReplaceAllString(text, "$1")
		next = bareLink.ReplaceAllStringFunc(next, func(link string) string {
			return "(link removed)" + link[len(strings.TrimRight(link, ".,;:!?)")):]
		})
		if next == text {
			return strings.ReplaceAll(text, "](", "] (")
		}
		text = next
	}
}
