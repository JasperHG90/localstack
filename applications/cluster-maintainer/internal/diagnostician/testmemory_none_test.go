//go:build !grafeo

package diagnostician

import (
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/memory/memorytest"
)

func testMemory(t *testing.T) *memory.Memory {
	_, facts := memorytest.New(t)
	return facts
}
