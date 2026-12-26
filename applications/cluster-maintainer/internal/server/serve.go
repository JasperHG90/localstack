package server

import (
	"context"
	"errors"
	"log/slog"
	"net"
	"net/http"
	"time"
)

// Listen opens the program's address. It uses plain TCP, because the attacks on
// the sandbox try no multipath TCP socket.
func Listen(addr string) (net.Listener, error) {
	var config net.ListenConfig
	config.SetMultipathTCP(false)
	return config.Listen(context.Background(), "tcp", addr)
}

// Serve answers on listener until the program stops.
func Serve(name string, listener net.Listener, handler http.Handler) error {
	slog.Info("started", "agent", name, "address", listener.Addr().String())
	srv := &http.Server{Handler: handler, ReadHeaderTimeout: 5 * time.Second}
	if err := srv.Serve(listener); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
