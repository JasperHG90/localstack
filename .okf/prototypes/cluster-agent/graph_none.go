//go:build !grafeo

package main

import "errors"

func openGraph(string) (graph, error) {
	return nil, errors.New("this binary was built without -tags grafeo, so it has no memory")
}
