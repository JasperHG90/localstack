//go:build !grafeo

package memory

import "errors"

func openGraph(string) (Graph, error) {
	return nil, errors.New("this binary was built without -tags grafeo, so it has no memory")
}
