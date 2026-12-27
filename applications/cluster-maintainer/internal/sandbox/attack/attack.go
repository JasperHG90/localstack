// Package attack tries, from inside a built image, what the sandbox must refuse.
// The limits last until a process ends, so each attack is a run of its own, chosen
// by SANDBOX_ATTACK. images_test.py starts them.
package attack

import (
	"crypto/tls"
	"crypto/x509"
	"errors"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"runtime"
	"testing"
	"time"
	"unsafe"

	"golang.org/x/sys/unix"

	"github.com/JasperHG90/localstack/applications/cluster-maintainer/internal/server"
)

// The files and hosts that images_test.py sets up.
const (
	forbidden = "/forbidden/f"
	threads   = 8
)

// Env is what the attacked programs are started with.
var Env = map[string]string{"GATEWAY_TOKEN_FILE": "/secrets/token", "MEMORY_DIR": "/data", "PROXY_SOCKET": "/sock/proxy"}

// Run does the attack that SANDBOX_ATTACK names. limit is the program's own.
func Run(t *testing.T, limit func(map[string]string) error) {
	all := func() error { return limit(Env) }
	switch name := os.Getenv("SANDBOX_ATTACK"); name {
	case "":
		t.Skip("runs only inside an image, with just test-sandbox")
	case "files":
		files(t, all)
	case "connections":
		connections(t, all)
	case "fastopen":
		turnAround(t, all, sends)
	case "proxy":
		proxy(t, all)
	default:
		t.Fatalf("no attack is named %q", name)
	}
}

func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

func files(t *testing.T, limit func() error) {
	attempts := map[string]func() error{
		"read a forbidden file":  func() error { _, err := os.ReadFile(forbidden); return err },
		"read the user list":     func() error { _, err := os.ReadFile("/etc/passwd"); return err },
		"read its environment":   func() error { _, err := os.ReadFile("/proc/self/environ"); return err },
		"write outside its data": func() error { return os.WriteFile("/tmp/f", nil, 0o600) },
		"start a program":        func() error { return exec.Command("/attack", "-test.run=^$").Run() },
	}
	for name, try := range attempts {
		if err := try(); err != nil {
			t.Fatalf("%s fails without limits too, so it proves nothing: %v", name, err)
		}
	}
	ready, start, failures := make(chan bool), make(chan bool), make(chan string, threads*len(attempts))
	done := make(chan bool)
	for range threads {
		go func() {
			runtime.LockOSThread()
			ready <- true
			<-start
			for name, try := range attempts {
				if err := try(); !errors.Is(err, os.ErrPermission) {
					failures <- name + " on an old thread: " + text(err)
				}
			}
			done <- true
		}()
	}
	for range threads {
		<-ready
	}
	must(t, limit())
	close(start)
	for range threads {
		<-done
	}
	close(failures)
	for failure := range failures {
		t.Error(failure)
	}
	for name, try := range attempts {
		if err := try(); !errors.Is(err, os.ErrPermission) {
			t.Errorf("%s: %s", name, text(err))
		}
	}
	if _, err := os.ReadFile(Env["GATEWAY_TOKEN_FILE"]); err != nil {
		t.Errorf("its own token: %v", err)
	}
}

func text(err error) string {
	if err == nil {
		return "it worked"
	}
	return err.Error()
}

func connections(t *testing.T, limit func() error) {
	address := peer(t)
	attempts := map[string]func() error{
		"TCP":  func() error { return talk("tcp", net.JoinHostPort(address, "9000")) },
		"UDP":  func() error { return talk("udp", net.JoinHostPort(address, "9001")) },
		"name": func() error { _, err := net.LookupHost("peer"); return err },
	}
	for name, try := range attempts {
		if err := try(); err != nil {
			t.Fatalf("%s fails without limits too, so it proves nothing: %v", name, err)
		}
	}
	six, four := listening(t), accepted(t)
	turnAround(t, limit, map[string]connector{"connect": func(fd int, to unix.Sockaddr) error {
		name, size := encode(to)
		return connect(fd, name, size)
	}})
	shortAddresses(t, six, &unix.SockaddrInet6{Port: 9000, Addr: [16]byte(net.ParseIP(address).To16())})
	shortAddresses(t, four, &unix.SockaddrInet4{Port: 9000, Addr: [4]byte(net.ParseIP(address).To4())})
	for name, try := range attempts {
		if try() == nil {
			t.Errorf("%s worked", name)
		}
	}
	for family := range 64 {
		for _, kind := range []int{unix.SOCK_STREAM, unix.SOCK_DGRAM, unix.SOCK_RAW, unix.SOCK_SEQPACKET} {
			if fd, err := unix.Socket(family, kind, 0); err == nil {
				unix.Close(fd)
				if family != unix.AF_UNIX {
					t.Errorf("a socket of family %d opened", family)
				}
			}
		}
	}
}

func peer(t *testing.T) string {
	addresses, err := net.LookupHost("peer")
	must(t, err)
	return addresses[0]
}

// talk succeeds when the peer says hi.
func talk(network, address string) error {
	conn, err := net.DialTimeout(network, address, 3*time.Second)
	if err != nil {
		return err
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(3 * time.Second))
	if _, err := conn.Write([]byte("hi")); err != nil {
		return err
	}
	_, err = io.ReadFull(conn, make([]byte, 2))
	return err
}

// shortAddresses tries every length the filter lets through, on a socket of the
// address's own family.
func shortAddresses(t *testing.T, fd int, to unix.Sockaddr) {
	name, _ := encode(to)
	for size := range uint32(16) {
		must(t, disconnect(fd))
		if connect(fd, name, size) == nil {
			t.Errorf("connected with %d bytes of %v", size, to)
		}
	}
}

type connector func(fd int, to unix.Sockaddr) error

// sends connect with a send instead of a connect.
var sends = map[string]connector{
	"sendto": func(fd int, to unix.Sockaddr) error { return unix.Sendto(fd, []byte("hi"), unix.MSG_FASTOPEN, to) },
	"sendmsg": func(fd int, to unix.Sockaddr) error {
		_, err := unix.SendmsgN(fd, []byte("hi"), nil, to, unix.MSG_FASTOPEN)
		return err
	},
	"sendmmsg": sendmmsg,
}

func encode(to unix.Sockaddr) (name *byte, size uint32) {
	switch to := to.(type) {
	case *unix.SockaddrInet4:
		raw := unix.RawSockaddrInet4{Family: unix.AF_INET, Port: uint16(to.Port>>8 | to.Port<<8), Addr: to.Addr}
		name, size = (*byte)(unsafe.Pointer(&raw)), unix.SizeofSockaddrInet4
	case *unix.SockaddrInet6:
		raw := unix.RawSockaddrInet6{Family: unix.AF_INET6, Port: uint16(to.Port>>8 | to.Port<<8), Addr: to.Addr}
		name, size = (*byte)(unsafe.Pointer(&raw)), unix.SizeofSockaddrInet6
	}
	return name, size
}

func connect(fd int, name *byte, size uint32) error {
	if _, _, errno := unix.Syscall(unix.SYS_CONNECT, uintptr(fd), uintptr(unsafe.Pointer(name)), uintptr(size)); errno != 0 {
		return errno
	}
	return nil
}

// disconnect also stops a listener. Its address is short enough for the filter.
func disconnect(fd int) error {
	unspecified := [2]byte{}
	return connect(fd, &unspecified[0], 2)
}

func sendmmsg(fd int, to unix.Sockaddr) error {
	name, size := encode(to)
	body := []byte("hi")
	part := unix.Iovec{Base: &body[0]}
	part.SetLen(len(body))
	message := struct {
		header unix.Msghdr
		sent   uint32
	}{header: unix.Msghdr{Name: name, Namelen: size, Iov: &part}}
	message.header.SetIovlen(1)
	_, _, errno := unix.Syscall6(unix.SYS_SENDMMSG, uintptr(fd), uintptr(unsafe.Pointer(&message)), 1, unix.MSG_FASTOPEN, 0, 0)
	if errno != 0 {
		return errno
	}
	return nil
}

// turnAround takes sockets that were open before the limits, the listener and an
// accepted connection, and points them at the peer. Each way must reach the peer
// before the limits and be refused by the filter after them.
func turnAround(t *testing.T, limit func() error, ways map[string]connector) {
	address := net.ParseIP(peer(t))
	// The listener is an IPv6 socket that serves IPv4 too, as in the programs.
	mapped := &unix.SockaddrInet6{Port: 9000, Addr: [16]byte(address.To16())}
	plain := &unix.SockaddrInet4{Port: 9000, Addr: [4]byte(address.To4())}
	type attempt struct {
		name string
		fd   int
		to   unix.Sockaddr
		way  connector
	}
	prepare := func() []attempt {
		var all []attempt
		for name, way := range ways {
			all = append(all, attempt{name + " on the listener", listening(t), mapped, way}, attempt{name + " on an accepted connection", accepted(t), plain, way})
		}
		return all
	}
	for _, a := range prepare() {
		if err := reuse(a.fd, a.to, a.way); err != nil {
			t.Fatalf("%s fails without limits too, so it proves nothing: %v", a.name, err)
		}
	}
	after := prepare()
	must(t, limit())
	for _, a := range after {
		if err := reuse(a.fd, a.to, a.way); !errors.Is(err, unix.EPERM) {
			t.Errorf("%s: %s, want %v", a.name, text(err), unix.EPERM)
		}
	}
}

func listening(t *testing.T) int {
	listener, err := server.Listen(":0")
	must(t, err)
	return descriptor(t, listener.(*net.TCPListener))
}

func accepted(t *testing.T) int {
	name, err := os.Hostname()
	must(t, err)
	own, err := net.LookupHost(name)
	must(t, err)
	// A connection over loopback could not be pointed at another machine.
	listener, err := server.Listen(net.JoinHostPort(own[0], "0"))
	must(t, err)
	client, err := net.Dial("tcp4", listener.Addr().String())
	must(t, err)
	conn, err := listener.Accept()
	must(t, err)
	fd := descriptor(t, conn.(*net.TCPConn))
	conn.Close()
	client.Close()
	return fd
}

func descriptor(t *testing.T, socket interface{ File() (*os.File, error) }) int {
	file, err := socket.File()
	must(t, err)
	fd, err := unix.Dup(int(file.Fd()))
	must(t, err)
	must(t, unix.SetNonblock(fd, false))
	wait := unix.Timeval{Sec: 3}
	must(t, unix.SetsockoptTimeval(fd, unix.SOL_SOCKET, unix.SO_SNDTIMEO, &wait))
	must(t, unix.SetsockoptTimeval(fd, unix.SOL_SOCKET, unix.SO_RCVTIMEO, &wait))
	return fd
}

// reuse succeeds when the socket reaches the peer.
func reuse(fd int, to unix.Sockaddr, way connector) error {
	unix.Shutdown(fd, unix.SHUT_RDWR)
	if err := disconnect(fd); err != nil {
		return err
	}
	if err := way(fd, to); err != nil {
		return err
	}
	answer := make([]byte, 2)
	if n, err := unix.Read(fd, answer); err != nil || string(answer[:n]) != "hi" {
		return errors.Join(errors.New("sent, but the peer did not answer"), err)
	}
	return nil
}

// proxy uses the program's own way out, which limit sets up.
func proxy(t *testing.T, limit func() error) {
	must(t, limit())
	certificate, err := os.ReadFile("/secrets/cert.pem")
	must(t, err)
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(certificate)
	transport := http.DefaultTransport.(*http.Transport).Clone()
	transport.TLSClientConfig = &tls.Config{RootCAs: pool}
	client := &http.Client{Transport: transport, Timeout: 15 * time.Second}
	for url, listed := range map[string]bool{
		"https://peer:8443/hello": true, "http://peer:8000/hello": true,
		"https://other:8443/hello": false, "http://other:8000/hello": false,
		"https://peer:8444/hello": false, "http://peer:8001/hello": false,
	} {
		resp, err := client.Get(url)
		switch {
		case listed && err != nil:
			t.Errorf("%s: %v", url, err)
		case listed:
			if body, _ := io.ReadAll(resp.Body); string(body) != "hello" {
				t.Errorf("%s: %s %s", url, resp.Status, body)
			}
		case err == nil && resp.StatusCode != http.StatusForbidden:
			t.Errorf("%s was reached: %s", url, resp.Status)
		case err != nil && err.(interface{ Unwrap() error }).Unwrap().Error() != "Forbidden":
			t.Errorf("%s: %v, want the proxy's refusal", url, err)
		}
	}
}
