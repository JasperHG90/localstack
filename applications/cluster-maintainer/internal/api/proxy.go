package api

import (
	"context"
	"net"
	"net/http"
	"net/url"
)

// UseProxy sends every request of this program through the proxy on a Unix socket,
// its only way out. The proxy looks up the names.
func UseProxy(socket string) {
	http.DefaultTransport = proxyTransport(socket)
}

func proxyTransport(socket string) *http.Transport {
	transport := http.DefaultTransport.(*http.Transport).Clone()
	transport.Proxy = http.ProxyURL(&url.URL{Scheme: "http", Host: "proxy"})
	transport.DialContext = func(ctx context.Context, _, _ string) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "unix", socket)
	}
	return transport
}
