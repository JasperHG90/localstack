// Probe: limits itself with Landlock and seccomp, then reports what still works.
// Usage: probe serve | archinfo | run <landlock: none|tsync|allthreads> <seccomp: none|elastic|raw>
package main

import (
	"errors"
	"fmt"
	"net"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"

	seccomp "github.com/elastic/go-seccomp-bpf"
	"github.com/elastic/go-seccomp-bpf/arch"
	"github.com/landlock-lsm/go-landlock/landlock"
	ll "github.com/landlock-lsm/go-landlock/landlock/syscall"
	"golang.org/x/sys/unix"
)

const threads = 8

func must(what string, err error) {
	if err != nil {
		fmt.Printf("SETUP-FAIL %s: %v\n", what, err)
		os.Exit(3)
	}
}

func applyLandlock(mode string) {
	// V4 is the oldest ABI with TCP rules. No BestEffort: a kernel that cannot apply it is an error.
	cfg := landlock.V4
	// /probe stays executable for Landlock, so a refused exec can only come from seccomp.
	rules := []landlock.Rule{
		landlock.ROFiles("/probe", "/allowed", "/etc/resolv.conf", "/etc/hosts"),
		landlock.RWDirs("/data"),
		landlock.RWFiles("/dev/null"),
		landlock.ConnectTCP(8080),
	}
	switch mode {
	case "none":
	case "tsync":
		must("landlock", cfg.Restrict(rules...))
	case "allthreads":
		// The path go-landlock takes on kernels older than ABI 8.
		fd, flags, err := cfg.NewRulesetFD(rules...)
		must("ruleset", err)
		must("nnp", ll.AllThreadsPrctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
		must("restrict_self", ll.AllThreadsLandlockRestrictSelf(fd, flags))
		unix.Close(fd)
	default:
		must("mode", errors.New(mode))
	}
}

var auditArch = map[string]uint32{
	"arm64": unix.AUDIT_ARCH_AARCH64, "riscv64": unix.AUDIT_ARCH_RISCV64, "amd64": unix.AUDIT_ARCH_X86_64,
}

func applySeccomp(mode string) {
	switch mode {
	case "none":
	case "elastic":
		must("seccomp", seccomp.LoadFilter(seccomp.Filter{
			NoNewPrivs: true, Flag: seccomp.FilterFlagTSync,
			Policy: seccomp.Policy{DefaultAction: seccomp.ActionAllow, Syscalls: []seccomp.SyscallGroup{
				{Action: seccomp.ActionErrno, Names: []string{"execve", "execveat"}}}},
		}))
	case "raw":
		a, ok := auditArch[runtime.GOARCH]
		if !ok {
			must("arch", errors.New(runtime.GOARCH))
		}
		deny := uint32(unix.SECCOMP_RET_ERRNO | unix.EPERM)
		f := []unix.SockFilter{
			{Code: unix.BPF_LD | unix.BPF_W | unix.BPF_ABS, K: 4},
			{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, Jt: 1, K: a},
			{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_KILL_PROCESS},
			{Code: unix.BPF_LD | unix.BPF_W | unix.BPF_ABS, K: 0},
			{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, Jt: 2, K: unix.SYS_EXECVE},
			{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, Jt: 1, K: unix.SYS_EXECVEAT},
			{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_ALLOW},
			{Code: unix.BPF_RET | unix.BPF_K, K: deny},
		}
		prog := unix.SockFprog{Len: uint16(len(f)), Filter: &f[0]}
		runtime.LockOSThread()
		must("nnp", unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
		r, _, e := unix.Syscall(unix.SYS_SECCOMP, unix.SECCOMP_SET_MODE_FILTER, unix.SECCOMP_FILTER_FLAG_TSYNC, uintptr(unsafe.Pointer(&prog)))
		runtime.UnlockOSThread()
		if e != 0 || r != 0 {
			must("seccomp tsync", fmt.Errorf("ret=%d errno=%v", r, e))
		}
	default:
		must("mode", errors.New(mode))
	}
}

func result(err error) string {
	var e syscall.Errno
	switch {
	case err == nil:
		return "ok"
	case errors.As(err, &e):
		return unix.ErrnoName(e)
	}
	return "err:" + strings.ReplaceAll(err.Error(), " ", "_")
}

func read(p string) error { _, err := os.ReadFile(p); return err }

func dial(addr string) error {
	c, err := net.DialTimeout("tcp", addr, 3*time.Second)
	if err != nil {
		return err
	}
	defer c.Close()
	b := make([]byte, 2)
	_, err = c.Read(b)
	return err
}

func checks() string {
	r := []string{
		"allowed_read=" + result(read("/allowed/a")),
		"forbidden_read=" + result(read("/forbidden/f")),
		"exec=" + result(exec.Command("/probe", "true").Run()),
		"data_write=" + result(os.WriteFile(fmt.Sprintf("/data/%d", unix.Gettid()), []byte("x"), 0o600)),
		"tcp_8080=" + result(dial("spikepeer:8080")),
		"tcp_8081=" + result(dial("spikepeer:8081")),
	}
	return strings.Join(r, " ")
}

func serve() {
	for _, p := range []string{":8080", ":8081"} {
		l, err := net.Listen("tcp", p)
		must("listen", err)
		go func() {
			for {
				if c, err := l.Accept(); err == nil {
					c.Write([]byte("hi"))
					c.Close()
				}
			}
		}()
	}
	fmt.Println("listening")
	select {}
}

func main() {
	switch os.Args[1] {
	case "true":
		return
	case "serve":
		serve()
	case "archinfo":
		for _, a := range []string{"arm64", "amd64", "riscv64"} {
			_, err := arch.GetInfo(a)
			fmt.Printf("ELASTIC %s err=%v\n", a, err)
		}
		return
	}
	abi, err := ll.LandlockGetABIVersion()
	fmt.Printf("ABI %d err=%v\n", abi, err)
	st, _ := os.ReadFile("/proc/self/status")
	var env []string
	for _, l := range strings.Split(string(st), "\n") {
		for _, k := range []string{"Uid:", "CapEff:", "CapBnd:", "NoNewPrivs:", "Seccomp:", "Seccomp_filters:"} {
			if strings.HasPrefix(l, k) {
				env = append(env, strings.Join(strings.Fields(l), " "))
			}
		}
	}
	fmt.Println("ENV", strings.Join(env, "; "), "; rootfs_write="+result(os.WriteFile("/x", nil, 0o600)))

	// Threads that exist before the limits are applied, each pinned to its goroutine.
	start, ready, out := make(chan bool), make(chan bool), make(chan string, threads)
	for range threads {
		go func() {
			runtime.LockOSThread()
			before := unix.Gettid()
			ready <- true
			<-start
			c := checks()
			if unix.Gettid() != before {
				c = "MOVED"
			}
			out <- c
		}()
	}
	for range threads {
		<-ready
	}
	applyLandlock(os.Args[2])
	applySeccomp(os.Args[3])
	fmt.Println("MAIN", checks())
	close(start)
	seen := map[string]int{}
	for range threads {
		seen[<-out]++
	}
	for k, n := range seen {
		fmt.Printf("OLDTHREADS %d %s\n", n, k)
	}
}
