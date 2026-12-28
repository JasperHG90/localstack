package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/api"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/components"
	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/maintainer"
)

func TestTheFakeRepositoryHoldsEveryPin(t *testing.T) {
	srv := httptest.NewServer(world())
	defer srv.Close()
	repo := &maintainer.Repo{Name: "me/lab", API: api.New(srv.URL, &http.Client{Timeout: time.Second}), Archives: srv.URL + "/archives"}
	snapshot, err := repo.Snapshot(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	components, err := components.Load()
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range components {
		if _, err := snapshot.Pinned(c); err != nil {
			t.Error(err)
		}
	}
}
