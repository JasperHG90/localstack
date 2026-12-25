//go:build grafeo

package diagnostician

import (
	"encoding/json"

	grafeo "github.com/GrafeoDB/grafeo/crates/bindings/go"
)

// memoryLimit is fixed because Grafeo cannot see the container's limit from inside
// the sandbox, and would then take 768 MiB.
const memoryLimit uint64 = 256 << 20

type grafeoGraph struct{ db *grafeo.Database }

func openGraph(path string) (graph, error) {
	limit := memoryLimit
	db, err := grafeo.OpenWithOptions(path, &grafeo.Options{MemoryLimit: &limit})
	if err != nil {
		return nil, err
	}
	return grafeoGraph{db}, nil
}

func (g grafeoGraph) write(params map[string]any, statements ...string) error {
	body, err := json.Marshal(params)
	if err != nil {
		return err
	}
	tx, err := g.db.BeginTransaction()
	if err != nil {
		return err
	}
	for _, statement := range statements {
		if _, err := tx.ExecuteLanguage("cypher", statement, string(body)); err != nil {
			tx.Rollback()
			return err
		}
	}
	return tx.Commit()
}

func (g grafeoGraph) read(query string, params map[string]any, out any) error {
	body, err := json.Marshal(params)
	if err != nil {
		return err
	}
	result, err := g.db.ExecuteCypherWithParams(query, string(body))
	if err != nil {
		return err
	}
	if body, err = json.Marshal(result.Rows); err != nil {
		return err
	}
	return json.Unmarshal(body, out)
}

func (g grafeoGraph) close() error { return g.db.Close() }
