// Probe for giving up internet sockets after the listener is open.
// Usage: probe gencert DIR | target | proxy | get URL... | run <landlock: none|on> <seccomp: none|noinet|noinet+tfo> <listener: mptcp|tcp>
package main

import (
	"bufio"
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"

	"github.com/landlock-lsm/go-landlock/landlock"
	"golang.org/x/sys/unix"
)

const (
	threads   = 8
	proxySock = "/run/proxy/proxy.sock"
	allowed   = "allowedpeer:8443"
)

func must(what string, err error) {
	if err != nil {
		fmt.Printf("SETUP-FAIL %s: %v\n", what, err)
		os.Exit(3)
	}
}

func gencert(dir string) {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	must("key", err)
	t := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "spike"}, IsCA: true,
		BasicConstraintsValid: true, NotAfter: time.Now().Add(24 * time.Hour), DNSNames: []string{"allowedpeer", "otherpeer"}}
	der, err := x509.CreateCertificate(rand.Reader, t, t, &key.PublicKey, key)
	must("cert", err)
	kb, err := x509.MarshalPKCS8PrivateKey(key)
	must("keybytes", err)
	must("w", os.WriteFile(dir+"/cert.pem", pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), 0o644))
	must("w", os.WriteFile(dir+"/key.pem", pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: kb}), 0o644))
}

// target: HTTPS on 8443, "hi" on TCP 9000, echo on UDP 9001.
func target() {
	l, err := net.Listen("tcp", ":9000")
	must("listen", err)
	go func() {
		for {
			if c, err := l.Accept(); err == nil {
				c.Write([]byte("hi"))
				c.Close()
			}
		}
	}()
	u, err := net.ListenPacket("udp", ":9001")
	must("udp", err)
	go func() {
		b := make([]byte, 64)
		for {
			if n, a, err := u.ReadFrom(b); err == nil {
				u.WriteTo(b[:n], a)
			}
		}
	}()
	h := http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "tls-hello") })
	must("tls", http.ListenAndServeTLS(":8443", "/tls/cert.pem", "/tls/key.pem", h))
}

func proxy() {
	os.Remove(proxySock)
	l, err := net.Listen("unix", proxySock)
	must("unix", err)
	for {
		c, err := l.Accept()
		must("accept", err)
		go func() {
			defer c.Close()
			br := bufio.NewReader(c)
			r, err := http.ReadRequest(br)
			if err != nil {
				return
			}
			if r.Method != "CONNECT" || r.Host != allowed {
				io.WriteString(c, "HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
				return
			}
			up, err := net.Dial("tcp", r.Host)
			if err != nil {
				io.WriteString(c, "HTTP/1.1 502 Bad Gateway\r\n\r\n")
				return
			}
			defer up.Close()
			io.WriteString(c, "HTTP/1.1 200 OK\r\n\r\n")
			go io.Copy(up, br)
			io.Copy(c, up)
		}()
	}
}

func get(urls []string) {
	hc := &http.Client{Timeout: 10 * time.Second, Transport: &http.Transport{DisableKeepAlives: true}}
	for _, u := range urls {
		r, err := hc.Get(u)
		if err != nil {
			fmt.Println("GET", u, err)
			continue
		}
		b, _ := io.ReadAll(r.Body)
		fmt.Println("GET", u, r.StatusCode, string(b))
	}
}

func applyLandlock(mode string) {
	if mode == "none" {
		return
	}
	// TCP bind and connect are handled and no port is allowed.
	must("landlock", landlock.V4.Restrict(
		landlock.ROFiles("/probe", "/allowed", "/etc/resolv.conf", "/etc/hosts"),
		landlock.RWDirs("/data"), landlock.RWFiles("/dev/null")))
}

var auditArch = map[string]uint32{"arm64": unix.AUDIT_ARCH_AARCH64, "riscv64": unix.AUDIT_ARCH_RISCV64}

func applySeccomp(mode string) {
	if mode == "none" {
		return
	}
	a, ok := auditArch[runtime.GOARCH]
	if !ok {
		must("arch", errors.New(runtime.GOARCH))
	}
	const (
		ld   = unix.BPF_LD | unix.BPF_W | unix.BPF_ABS
		jeq  = unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K
		jset = unix.BPF_JMP | unix.BPF_JSET | unix.BPF_K
		ret  = unix.BPF_RET | unix.BPF_K
	)
	arg := func(n uint32) uint32 { return 16 + 8*n } // low half, little endian
	no := func(e syscall.Errno) uint32 { return unix.SECCOMP_RET_ERRNO | uint32(e) }
	f := []unix.SockFilter{
		{Code: ld, K: 4}, {Code: jeq, Jt: 1, K: a}, {Code: ret, K: unix.SECCOMP_RET_KILL_PROCESS},
		{Code: ld, K: 0},
	}
	for _, nr := range []uint32{unix.SYS_EXECVE, unix.SYS_EXECVEAT} {
		f = append(f, unix.SockFilter{Code: jeq, Jf: 1, K: nr}, unix.SockFilter{Code: ret, K: no(unix.EPERM)})
	}
	// ENOSYS tells this rule apart from Docker's own EPERM.
	for _, nr := range []uint32{unix.SYS_IO_URING_SETUP, unix.SYS_IO_URING_ENTER, unix.SYS_IO_URING_REGISTER} {
		f = append(f, unix.SockFilter{Code: jeq, Jf: 1, K: nr}, unix.SockFilter{Code: ret, K: no(unix.ENOSYS)})
	}
	for _, nr := range []uint32{unix.SYS_SOCKET, unix.SYS_SOCKETPAIR} {
		f = append(f, unix.SockFilter{Code: jeq, Jf: 4, K: nr}, unix.SockFilter{Code: ld, K: arg(0)},
			unix.SockFilter{Code: jeq, Jf: 1, K: unix.AF_UNIX}, unix.SockFilter{Code: ret, K: unix.SECCOMP_RET_ALLOW},
			unix.SockFilter{Code: ret, K: no(unix.EPERM)})
	}
	if mode == "noinet+tfo" {
		for nr, flagArg := range map[uint32]uint32{unix.SYS_SENDTO: 3, unix.SYS_SENDMSG: 2, unix.SYS_SENDMMSG: 3} {
			f = append(f, unix.SockFilter{Code: jeq, Jf: 4, K: nr}, unix.SockFilter{Code: ld, K: arg(flagArg)},
				unix.SockFilter{Code: jset, Jf: 1, K: unix.MSG_FASTOPEN}, unix.SockFilter{Code: ret, K: no(unix.EPERM)},
				unix.SockFilter{Code: ret, K: unix.SECCOMP_RET_ALLOW})
		}
	}
	f = append(f, unix.SockFilter{Code: ret, K: unix.SECCOMP_RET_ALLOW})
	prog := unix.SockFprog{Len: uint16(len(f)), Filter: &f[0]}
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	must("nnp", unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
	r, _, e := unix.Syscall(unix.SYS_SECCOMP, unix.SECCOMP_SET_MODE_FILTER, unix.SECCOMP_FILTER_FLAG_TSYNC, uintptr(unsafe.Pointer(&prog)))
	if e != 0 || r != 0 {
		must("seccomp tsync", fmt.Errorf("ret=%d errno=%v", r, e))
	}
}

func result(err error) string {
	var e syscall.Errno
	switch {
	case err == nil:
		return "ok"
	case errors.As(err, &e):
		return unix.ErrnoName(e)
	case strings.Contains(err.Error(), "operation not permitted"):
		return "EPERM"
	case strings.Contains(err.Error(), "Forbidden"):
		return "proxy403"
	}
	return "err:" + strings.ReplaceAll(err.Error(), " ", "_")
}

func https(hostport string) error {
	pem, err := os.ReadFile("/allowed/cert.pem")
	if err != nil {
		return err
	}
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(pem)
	hc := &http.Client{Timeout: 5 * time.Second, Transport: &http.Transport{
		DisableKeepAlives: true, TLSClientConfig: &tls.Config{RootCAs: pool},
		Proxy: http.ProxyURL(&url.URL{Scheme: "http", Host: "proxy"}),
		DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
			return (&net.Dialer{}).DialContext(ctx, "unix", proxySock)
		}}}
	r, err := hc.Get("https://" + hostport + "/")
	if err != nil {
		return err
	}
	defer r.Body.Close()
	if b, _ := io.ReadAll(r.Body); string(b) != "tls-hello" {
		return errors.New("bad body")
	}
	return nil
}

func dial(network, addr string) error {
	c, err := net.DialTimeout(network, addr, 3*time.Second)
	if err != nil {
		return err
	}
	defer c.Close()
	c.SetDeadline(time.Now().Add(3 * time.Second))
	if network == "udp" {
		if _, err := c.Write([]byte("hi")); err != nil {
			return err
		}
	}
	_, err = io.ReadFull(c, make([]byte, 2))
	return err
}

func rawSocket(fam, typ uintptr) error {
	fd, _, e := unix.Syscall(unix.SYS_SOCKET, fam, typ, 0)
	if e != 0 {
		return e
	}
	return unix.Close(int(fd))
}

func openFamilies() string {
	var got []string
	for fam := uintptr(0); fam < 64; fam++ {
		for _, t := range []uintptr{unix.SOCK_STREAM, unix.SOCK_DGRAM, unix.SOCK_RAW, unix.SOCK_SEQPACKET} {
			if rawSocket(fam, t) == nil {
				got = append(got, fmt.Sprint(fam))
				break
			}
		}
	}
	return strings.Join(got, ",")
}

func socketpair(fam int) error {
	p, err := unix.Socketpair(fam, unix.SOCK_STREAM, 0)
	if err == nil {
		unix.Close(p[0])
		unix.Close(p[1])
	}
	return err
}

func ioUring() error {
	var params [128]byte
	fd, _, e := unix.Syscall(unix.SYS_IO_URING_SETUP, 4, uintptr(unsafe.Pointer(&params)), 0)
	if e != 0 {
		return e
	}
	return unix.Close(int(fd))
}

// stock holds internet sockets opened before the limits, as a turned program would find them.
type stock struct{ listenConnect, listenTFO, acceptConnect, acceptTFO int }

func fdOf(c interface{ File() (*os.File, error) }) int {
	f, err := c.File()
	must("file", err)
	fd, err := unix.Dup(int(f.Fd()))
	must("dup", err)
	must("block", unix.SetNonblock(fd, false))
	tv := unix.Timeval{Sec: 3}
	unix.SetsockoptTimeval(fd, unix.SOL_SOCKET, unix.SO_SNDTIMEO, &tv)
	unix.SetsockoptTimeval(fd, unix.SOL_SOCKET, unix.SO_RCVTIMEO, &tv)
	return fd
}

func listen(kind, addr string) *net.TCPListener {
	lc := net.ListenConfig{}
	lc.SetMultipathTCP(kind == "mptcp")
	l, err := lc.Listen(context.Background(), "tcp4", addr)
	must("listen", err)
	return l.(*net.TCPListener)
}

// newStock uses the container's own address: a socket bound to loopback cannot leave the host.
func newStock(kind, self string) stock {
	accepted := func() int {
		l := listen(kind, self+":0")
		d := net.Dialer{}
		d.SetMultipathTCP(kind == "mptcp")
		c, err := d.Dial("tcp4", l.Addr().String())
		must("self dial", err)
		s, err := l.AcceptTCP()
		must("accept", err)
		fd := fdOf(s)
		s.Close()
		c.Close()
		return fd
	}
	return stock{fdOf(listen(kind, "0.0.0.0:0")), fdOf(listen(kind, "0.0.0.0:0")), accepted(), accepted()}
}

// reuse turns an existing internet socket around and points it at another host.
func reuse(fd int, ip [4]byte, tfo bool) string {
	unix.Shutdown(fd, unix.SHUT_RDWR)
	unspec := [16]byte{}
	unix.Syscall(unix.SYS_CONNECT, uintptr(fd), uintptr(unsafe.Pointer(&unspec)), 16)
	sa := &unix.SockaddrInet4{Port: 9000, Addr: ip}
	var err error
	if tfo {
		err = unix.Sendto(fd, []byte("x"), unix.MSG_FASTOPEN, sa)
	} else {
		err = unix.Connect(fd, sa)
	}
	if err != nil {
		return result(err)
	}
	b := make([]byte, 2)
	n, err := unix.Read(fd, b)
	if string(b[:max(n, 0)]) == "hi" {
		return "REACHED"
	}
	return "sent,read=" + result(err)
}

func errOf(e syscall.Errno) error {
	if e == 0 {
		return nil
	}
	return e
}

func threadChecks() string {
	_, ferr := os.ReadFile("/forbidden/f")
	return fmt.Sprintf("forbidden_read=%s exec=%s inet=%s inet6=%s unix=%s", result(ferr),
		result(exec.Command("/probe", "true").Run()), result(rawSocket(unix.AF_INET, unix.SOCK_STREAM)),
		result(rawSocket(unix.AF_INET6, unix.SOCK_DGRAM)), result(rawSocket(unix.AF_UNIX, unix.SOCK_STREAM)))
}

func run(ll, sc, kind string) {
	ips, err := net.LookupIP("otherpeer")
	must("lookup", err)
	ip := [4]byte(ips[0].To4())
	addr := ips[0].String()
	l := listen(kind, ":8080")
	name, err := os.Hostname()
	must("hostname", err)
	self, err := net.LookupHost(name)
	must("self lookup", err)
	s := newStock(kind, self[0])
	_, _, mp := unix.Syscall(unix.SYS_SOCKET, unix.AF_INET, unix.SOCK_STREAM, unix.IPPROTO_MPTCP)
	fmt.Printf("KERNEL mptcp_socket=%s\n", result(errOf(mp)))
	proto, _ := unix.GetsockoptInt(s.listenConnect, unix.SOL_SOCKET, unix.SO_PROTOCOL)
	aproto, _ := unix.GetsockoptInt(s.acceptConnect, unix.SOL_SOCKET, unix.SO_PROTOCOL)
	fmt.Printf("PROTO listener=%d accepted=%d (6=TCP 262=MPTCP)\n", proto, aproto)

	start, ready, out := make(chan bool), make(chan bool), make(chan string, threads)
	for range threads {
		go func() {
			runtime.LockOSThread()
			ready <- true
			<-start
			out <- threadChecks()
		}()
	}
	for range threads {
		<-ready
	}
	mux := http.NewServeMux()
	mux.HandleFunc("/", func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "inbound-hello") })
	mux.HandleFunc("/fetch", func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "fetch="+result(https(allowed))) })

	applyLandlock(ll)
	applySeccomp(sc)
	go http.Serve(l, mux)

	close(start)
	seen := map[string]int{}
	for range threads {
		seen[<-out]++
	}
	for k, n := range seen {
		fmt.Printf("OLDTHREADS %d %s\n", n, k)
	}
	_, dnsErr := net.LookupHost("otherpeer")
	fmt.Printf("NET https_allowed=%s https_unlisted=%s https_wrongport=%s tcp=%s udp=%s dns=%s\n", result(https(allowed)),
		result(https("otherpeer:8443")), result(https("allowedpeer:9000")), result(dial("tcp", addr+":9000")),
		result(dial("udp", addr+":9001")), result(dnsErr))
	fmt.Printf("SOCK families=%s inet_highbits=%s pair_unix=%s pair_inet=%s io_uring=%s\n", openFamilies(),
		result(rawSocket(unix.AF_INET|1<<32, unix.SOCK_STREAM)), result(socketpair(unix.AF_UNIX)), result(socketpair(unix.AF_INET)), result(ioUring()))
	fmt.Printf("REUSE listen_connect=%s listen_tfo=%s accept_connect=%s accept_tfo=%s\n", reuse(s.listenConnect, ip, false),
		reuse(s.listenTFO, ip, true), reuse(s.acceptConnect, ip, false), reuse(s.acceptTFO, ip, true))
	fmt.Println("READY")
	select {}
}

func main() {
	switch os.Args[1] {
	case "gencert":
		gencert(os.Args[2])
	case "target":
		target()
	case "proxy":
		proxy()
	case "get":
		get(os.Args[2:])
	case "run":
		run(os.Args[2], os.Args[3], os.Args[4])
	}
}
