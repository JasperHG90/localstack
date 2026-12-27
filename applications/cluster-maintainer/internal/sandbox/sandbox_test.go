package sandbox

import (
	"encoding/binary"
	"runtime"
	"slices"
	"strings"
	"testing"

	"golang.org/x/net/bpf"
	"golang.org/x/sys/unix"
)

const (
	allow  = unix.SECCOMP_RET_ALLOW
	kill   = unix.SECCOMP_RET_KILL_PROCESS
	refuse = unix.SECCOMP_RET_ERRNO | uint32(unix.EPERM)
)

// Runs the filter in a BPF interpreter, so that it can be tested for an
// architecture that is only emulated here: `just test-filter`.
func TestTheFilterOnThisArchitecture(t *testing.T) {
	filter, err := syscallFilter()
	if err != nil {
		t.Fatal(err)
	}
	var raw []bpf.RawInstruction
	for _, i := range filter {
		raw = append(raw, bpf.RawInstruction{Op: i.Code, Jt: i.Jt, Jf: i.Jf, K: i.K})
	}
	program, all := bpf.Disassemble(raw)
	if !all {
		t.Fatalf("not all of the filter is known: %v", program)
	}
	vm, err := bpf.NewVM(program)
	if err != nil {
		t.Fatal(err)
	}
	native := architectures[runtime.GOARCH]
	run := func(arch, call uint32, args ...uint32) uint32 {
		// The interpreter reads big endian words, so write them that way.
		data := make([]byte, 64)
		binary.BigEndian.PutUint32(data[0:], call)
		binary.BigEndian.PutUint32(data[4:], arch)
		for n, arg := range args {
			binary.BigEndian.PutUint32(data[16+8*n:], arg)
		}
		got, err := vm.Run(data)
		if err != nil {
			t.Fatal(err)
		}
		return uint32(got)
	}
	for name, c := range map[string]struct {
		got, want uint32
	}{
		"read":              {run(native, unix.SYS_READ), allow},
		"accept":            {run(native, unix.SYS_ACCEPT4), allow},
		"execve":            {run(native, unix.SYS_EXECVE), refuse},
		"execveat":          {run(native, unix.SYS_EXECVEAT), refuse},
		"io_uring":          {run(native, unix.SYS_IO_URING_SETUP), refuse},
		"unix socket":       {run(native, unix.SYS_SOCKET, unix.AF_UNIX), allow},
		"inet socket":       {run(native, unix.SYS_SOCKET, unix.AF_INET), refuse},
		"inet6 socket":      {run(native, unix.SYS_SOCKET, unix.AF_INET6), refuse},
		"netlink socket":    {run(native, unix.SYS_SOCKET, unix.AF_NETLINK), refuse},
		"inet pair":         {run(native, unix.SYS_SOCKETPAIR, unix.AF_INET), refuse},
		"bind":              {run(native, unix.SYS_BIND, 3, 0, 16), refuse},
		"connect proxy":     {run(native, unix.SYS_CONNECT, 3, 0, 15), allow},
		"connect ipv4":      {run(native, unix.SYS_CONNECT, 3, 0, 16), refuse},
		"connect ipv6":      {run(native, unix.SYS_CONNECT, 3, 0, 28), refuse},
		"connect negative":  {run(native, unix.SYS_CONNECT, 3, 0, 0xffffffff), refuse},
		"sendto":            {run(native, unix.SYS_SENDTO, 3, 0, 0, unix.MSG_NOSIGNAL), allow},
		"sendto fast open":  {run(native, unix.SYS_SENDTO, 3, 0, 0, unix.MSG_NOSIGNAL|unix.MSG_FASTOPEN), refuse},
		"sendmsg":           {run(native, unix.SYS_SENDMSG, 3, 0, 0), allow},
		"sendmsg fast open": {run(native, unix.SYS_SENDMSG, 3, 0, unix.MSG_FASTOPEN), refuse},
		"sendmmsg open":     {run(native, unix.SYS_SENDMMSG, 3, 0, 1, unix.MSG_FASTOPEN), refuse},
		"other arch":        {run(unix.AUDIT_ARCH_I386, unix.SYS_READ), kill},
	} {
		if c.got != c.want {
			t.Errorf("%s: %#x, want %#x", name, c.got, c.want)
		}
	}
	if runtime.GOARCH == "amd64" {
		if got := run(native, x32|unix.SYS_READ); got != kill {
			t.Errorf("an x32 call: %#x", got)
		}
	}
}

func TestSecretFolders(t *testing.T) {
	got, err := secretFolders(map[string]string{"A_FILE": "/secrets/a/token", "B_FILE": "", "MEMORY_DIR": "/data", "MODEL_URL": "/x/y"})
	if err != nil || !slices.Equal(got, []string{"/secrets/a"}) {
		t.Errorf("%v %v", got, err)
	}
	for _, path := range []string{"/token", "token", "secrets/token", "//token", "/a/../token"} {
		if _, err := secretFolders(map[string]string{"A_FILE": path}); err == nil || !strings.Contains(err.Error(), "A_FILE") {
			t.Errorf("%s: %v", path, err)
		}
	}
}

func TestAProxySocketTheFilterWouldRefuseIsAnError(t *testing.T) {
	err := Apply(map[string]string{"PROXY_SOCKET": "/sock/proxy12"})
	if err == nil || !strings.Contains(err.Error(), "PROXY_SOCKET=/sock/proxy12: give a path of at most 12 characters") {
		t.Error(err)
	}
	// The next error stops Apply before it limits this test.
	err = Apply(map[string]string{"PROXY_SOCKET": "/sock/proxy1", "TOKEN_FILE": "relative"})
	if err == nil || strings.Contains(err.Error(), "PROXY_SOCKET") {
		t.Error(err)
	}
}
