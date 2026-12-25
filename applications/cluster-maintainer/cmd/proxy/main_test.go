package main

import (
	"bufio"
	"context"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
)

func through(t *testing.T, proxy, via *httptest.Server) *http.Client {
	t.Helper()
	address, _ := url.Parse(proxy.URL)
	client := via.Client()
	client.Transport.(*http.Transport).Proxy = http.ProxyURL(address)
	return client
}

func TestOnlyListedHostsPass(t *testing.T) {
	hello := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { io.WriteString(w, "hello "+r.Host) })
	for _, start := range []func(http.Handler) *httptest.Server{httptest.NewServer, httptest.NewTLSServer} {
		listed, other := start(hello), start(hello)
		defer listed.Close()
		defer other.Close()
		address := listed.Listener.Addr().String()
		allowed, err := parseHosts(address)
		if err != nil {
			t.Fatal(err)
		}
		proxy := httptest.NewServer(newProxy(allowed))
		defer proxy.Close()
		client := through(t, proxy, listed)
		resp, err := client.Get(listed.URL)
		if err != nil {
			t.Fatal(err)
		}
		if body, _ := io.ReadAll(resp.Body); string(body) != "hello "+address {
			t.Errorf("%s: %s", listed.URL, body)
		}
		// The same machine on another port.
		if resp, err := client.Get(other.URL); err == nil && resp.StatusCode != http.StatusForbidden {
			t.Errorf("%s was reached: %s", other.URL, resp.Status)
		} else if err != nil && !strings.Contains(err.Error(), "Forbidden") {
			t.Error(err)
		}
	}
}

// The Host header must not choose a site other than the one that was checked.
func TestTheHostHeaderFollowsTheAddress(t *testing.T) {
	var got string
	site := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) { got = r.Host }))
	defer site.Close()
	address := site.Listener.Addr().String()
	proxy := httptest.NewServer(newProxy(hosts{address: true}))
	defer proxy.Close()
	conn, err := (&net.Dialer{}).DialContext(context.Background(), "tcp", proxy.Listener.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	io.WriteString(conn, "GET http://"+address+"/ HTTP/1.1\r\nHost: elsewhere\r\nConnection: close\r\n\r\n")
	if _, err := http.ReadResponse(bufio.NewReader(conn), nil); err != nil {
		t.Fatal(err)
	}
	if got != address {
		t.Errorf("the site got Host %q", got)
	}
}

func TestHostsAreCheckedAtTheStart(t *testing.T) {
	for _, list := range []string{"", "github.com", ":443", "github.com:", "a:1,,b:2"} {
		if _, err := parseHosts(list); err == nil {
			t.Errorf("%q was accepted", list)
		}
	}
	if got, err := parseHosts("API.github.com:443, a:1"); err != nil || !got["api.github.com:443"] || !got["a:1"] {
		t.Errorf("%v %v", got, err)
	}
}
