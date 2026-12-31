package ipnlocal

import (
	"bufio"
	"crypto/tls"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/netip"
	"os"
	"strings"
	"syscall"
	"testing"
	"time"

	"tailscale.com/ipn"
	"tailscale.com/tailcfg"
)

const spikeHost = "foo.test.ts.net"

// Drives the entry point tailscaled uses for a Funnel connection, with real TLS and raw
// HTTP/1.1 so that no client cleans the path.
func TestSpikeFunnelIngress(t *testing.T) {
	b := newTestBackend(t)
	spikeCert(t, b)
	send := func(target, method, uri string) (string, string, http.Header) {
		c, s := net.Pipe()
		defer c.Close()
		rst := make(chan bool, 1)
		go b.HandleIngressTCPConn(tailcfg.NodeView{}, ipn.HostPort(target), netip.MustParseAddrPort("203.0.113.7:1234"),
			func() (net.Conn, bool) { return s, true }, func() { rst <- true; s.Close() })
		c.SetDeadline(time.Now().Add(15 * time.Second))
		tc := tls.Client(c, &tls.Config{ServerName: spikeHost, InsecureSkipVerify: true})
		if err := tc.Handshake(); err != nil {
			select {
			case <-rst:
				return "RST", "", nil
			default:
				return "ERR " + err.Error(), "", nil
			}
		}
		body := `{"a": 1,  "b":"\u00e9"}`
		fmt.Fprintf(tc, "%s %s HTTP/1.1\r\nHost: %s:8443\r\nX-Hub-Signature-256: sha256=abc\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s", method, uri, spikeHost, len(body), body)
		res, err := http.ReadResponse(bufio.NewReader(tc), nil)
		if err != nil {
			return "ERR " + err.Error(), "", nil
		}
		rb, _ := io.ReadAll(res.Body)
		return fmt.Sprint(res.StatusCode), strings.TrimSpace(string(rb)), res.Header
	}
	const m = "/webhooks/github-triage"
	uris := []string{m, m + "?a=1", m + "/", m + "/x", m + "//", "/", m + "x", "/webhooks", "/webhooks/cluster-maintainer", "/v1/models", "/ui", "/WEBHOOKS/github-triage",
		m + "/../cluster-maintainer", m + "/%2e%2e/cluster-maintainer", m + "/..%2fcluster-maintainer", m + "/x/../../../v1/models",
		m + "/%252e%252e/cluster-maintainer", m + `/..\cluster-maintainer`, m + ";/../cluster-maintainer",
		"/v1/../webhooks/github-triage", "/webhooks%2fgithub-triage", "//webhooks/github-triage", m + "/../github-triage", "http://evil.example" + m, "*"}
	for _, name := range []string{"full", "stripped"} {
		raw, err := os.ReadFile(os.Getenv("SPIKE_OUT") + "/" + name + ".json")
		if err != nil {
			t.Fatal(err)
		}
		conf := new(ipn.ServeConfig)
		if err := json.Unmarshal(raw, conf); err != nil {
			t.Fatal(err)
		}
		if err := b.SetServeConfig(conf, ""); err != nil {
			t.Fatal(err)
		}
		for _, u := range uris {
			st, body, _ := send(spikeHost+":8443", "POST", u)
			t.Logf("RESULT\t%s\t%s\t%s\t%s", name, u, st, body)
		}
	}
	cpu := func() time.Duration {
		var u syscall.Rusage
		syscall.Getrusage(syscall.RUSAGE_SELF, &u)
		return time.Duration(u.Utime.Nano())
	}
	time.Sleep(time.Second)
	c0 := cpu()
	time.Sleep(3 * time.Second)
	t.Logf("RESULT\tcpu\tcores busy with no open request\t%.1f\t", (cpu()-c0).Seconds()/3)
	for _, target := range []string{spikeHost + ":443", "other.test.ts.net:8443"} {
		st, _, _ := send(target, "POST", m)
		t.Logf("RESULT\ttarget\t%s\t%s\t", target, st)
	}
}
