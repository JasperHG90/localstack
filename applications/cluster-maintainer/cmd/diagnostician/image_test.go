package main

import (
	"testing"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/sandbox/attack"
)

func TestInsideTheImage(t *testing.T) { attack.Run(t, limit) }
