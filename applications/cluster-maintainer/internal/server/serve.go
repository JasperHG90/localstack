package server

import (
	"errors"
	"log/slog"
	"net/http"
	"time"
)

// Serve answers on addr until the program stops.
func Serve(name, addr string, handler http.Handler) error {
	slog.Info("started", "agent", name, "address", addr)
	srv := &http.Server{Addr: addr, Handler: handler, ReadHeaderTimeout: 5 * time.Second}
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
