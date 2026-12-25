// Package secrets recognizes credentials in text.
package secrets

import "regexp"

var secret = regexp.MustCompile(`-----BEGIN[A-Z ]* PRIVATE KEY|hv[sbr]\.[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,}|AKIA[A-Z2-7]{16}|sk-[A-Za-z0-9_-]{32,}|eyJ[A-Za-z0-9_-]{16,}\.eyJ`)

// Found reports whether text holds what looks like a credential.
func Found(text string) bool { return secret.MatchString(text) }
