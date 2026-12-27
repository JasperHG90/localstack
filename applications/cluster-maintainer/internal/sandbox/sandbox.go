// Package sandbox takes rights away from the running program, for good: files
// outside a list, new processes, and every internet socket but those already open.
package sandbox

import (
	"errors"
	"fmt"
	"path/filepath"
	"runtime"
	"strings"
	"unsafe"

	"github.com/landlock-lsm/go-landlock/landlock"
	ll "github.com/landlock-lsm/go-landlock/landlock/syscall"
	"golang.org/x/sys/unix"
)

// minABI is the first Landlock version that limits every way to change a file,
// truncating it included (Linux 6.2).
const minABI = 3

// longestAddress is the longest address a program may connect to, in bytes. An open
// listener can be turned into an outgoing connection, and seccomp sees the length of
// an address but not the address. IPv4 needs 16 bytes and IPv6 24, so what is left
// is a Unix socket with a short path.
const longestAddress = 15

// longestSocket is the longest path to the proxy: an address also holds two bytes
// for its family and one to end the path.
const longestSocket = longestAddress - 3

// certificates is where the images keep the public certificate authorities.
const certificates = "/etc/ssl/certs"

// Apply limits every thread to the folders of env's *_FILE settings, the
// certificates and the writable folders. Open the listener first. A kernel that
// cannot apply all of it is an error, and the caller must then stop.
func Apply(env map[string]string, writable ...string) error {
	if socket := env["PROXY_SOCKET"]; len(socket) > longestSocket {
		return fmt.Errorf("PROXY_SOCKET=%s: give a path of at most %d characters, since the sandbox refuses a connection to a longer address", socket, longestSocket)
	}
	if err := limitFiles(env, writable...); err != nil {
		return err
	}
	return limitSyscalls()
}

// limitFiles is the Landlock half of Apply.
func limitFiles(env map[string]string, writable ...string) error {
	version, err := ll.LandlockGetABIVersion()
	if err != nil {
		return fmt.Errorf("this kernel has no Landlock, and the sandbox needs Landlock ABI %d (Linux 6.2): %w", minABI, err)
	}
	if version < minABI {
		return fmt.Errorf("this kernel has Landlock ABI %d, and the sandbox needs Landlock ABI %d (Linux 6.2)", version, minABI)
	}
	folders, err := secretFolders(env)
	if err != nil {
		return err
	}
	rules := []landlock.Rule{landlock.RODirs(certificates).IgnoreIfMissing(), landlock.RODirs(folders...), landlock.RWDirs(writable...)}
	if err := landlock.V3.Restrict(rules...); err != nil {
		return fmt.Errorf("the Landlock limits were not applied: %w", err)
	}
	return nil
}

// secretFolders returns folders, not files: a token that is replaced by a rename is
// a new file, which a rule on the old one does not cover.
func secretFolders(env map[string]string) ([]string, error) {
	var folders []string
	for name, path := range env {
		if !strings.HasSuffix(name, "_FILE") || path == "" {
			continue
		}
		folder := filepath.Dir(path)
		if !filepath.IsAbs(path) || folder == "/" {
			return nil, fmt.Errorf("%s=%s: give an absolute path in a folder of its own, since the program may read that whole folder", name, path)
		}
		folders = append(folders, folder)
	}
	return folders, nil
}

// limitSyscalls is the seccomp half of Apply.
func limitSyscalls() error {
	filter, err := syscallFilter()
	if err != nil {
		return err
	}
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	if err := unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0); err != nil {
		return fmt.Errorf("the seccomp filter was not loaded: %w", err)
	}
	program := unix.SockFprog{Len: uint16(len(filter)), Filter: &filter[0]}
	thread, _, errno := unix.Syscall(unix.SYS_SECCOMP, unix.SECCOMP_SET_MODE_FILTER, unix.SECCOMP_FILTER_FLAG_TSYNC, uintptr(unsafe.Pointer(&program)))
	if errno != 0 {
		return fmt.Errorf("the seccomp filter was not loaded: %w", errno)
	}
	if thread != 0 {
		return fmt.Errorf("the seccomp filter was not loaded: thread %d did not take it", thread)
	}
	return nil
}

// architectures are those the images are built for. All are little endian, which
// the filter relies on.
var architectures = map[string]uint32{
	"amd64":   unix.AUDIT_ARCH_X86_64,
	"arm64":   unix.AUDIT_ARCH_AARCH64,
	"riscv64": unix.AUDIT_ARCH_RISCV64,
}

// x32 marks a system call of amd64's second ABI, whose numbers differ.
const x32 = 0x40000000

func syscallFilter() ([]unix.SockFilter, error) {
	arch, ok := architectures[runtime.GOARCH]
	if !ok {
		return nil, errors.New("there is no seccomp filter for " + runtime.GOARCH)
	}
	const (
		number, archField = 0, 4 // offsets in struct seccomp_data
		load              = unix.BPF_LD | unix.BPF_W | unix.BPF_ABS
		ifEqual           = unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K
		ifAtLeast         = unix.BPF_JMP | unix.BPF_JGE | unix.BPF_K
		ifAnyBit          = unix.BPF_JMP | unix.BPF_JSET | unix.BPF_K
		answer            = unix.BPF_RET | unix.BPF_K
		refuse            = unix.SECCOMP_RET_ERRNO | uint32(unix.EPERM)
	)
	argument := func(n uint32) uint32 { return 16 + 8*n } // its low half
	filter := []unix.SockFilter{
		{Code: load, K: archField},
		{Code: ifEqual, Jt: 1, K: arch},
		{Code: answer, K: unix.SECCOMP_RET_KILL_PROCESS},
		{Code: load, K: number},
	}
	if runtime.GOARCH == "amd64" {
		filter = append(filter, unix.SockFilter{Code: ifAtLeast, Jf: 1, K: x32}, unix.SockFilter{Code: answer, K: unix.SECCOMP_RET_KILL_PROCESS})
	}
	// A listener could be moved to another port with bind. io_uring opens sockets
	// without a system call this filter would see.
	for _, call := range []uint32{unix.SYS_EXECVE, unix.SYS_EXECVEAT, unix.SYS_BIND, unix.SYS_IO_URING_SETUP, unix.SYS_IO_URING_ENTER, unix.SYS_IO_URING_REGISTER} {
		filter = append(filter, unix.SockFilter{Code: ifEqual, Jf: 1, K: call}, unix.SockFilter{Code: answer, K: refuse})
	}
	for _, call := range []uint32{unix.SYS_SOCKET, unix.SYS_SOCKETPAIR} {
		filter = append(filter,
			unix.SockFilter{Code: ifEqual, Jf: 4, K: call},
			unix.SockFilter{Code: load, K: argument(0)},
			unix.SockFilter{Code: ifEqual, Jf: 1, K: unix.AF_UNIX},
			unix.SockFilter{Code: answer, K: unix.SECCOMP_RET_ALLOW},
			unix.SockFilter{Code: answer, K: refuse})
	}
	filter = append(filter,
		unix.SockFilter{Code: ifEqual, Jf: 4, K: unix.SYS_CONNECT},
		unix.SockFilter{Code: load, K: argument(2)},
		unix.SockFilter{Code: ifAtLeast, Jf: 1, K: longestAddress + 1},
		unix.SockFilter{Code: answer, K: refuse},
		unix.SockFilter{Code: answer, K: unix.SECCOMP_RET_ALLOW})
	// A send with this flag connects, too.
	for _, send := range []struct{ call, flags uint32 }{{unix.SYS_SENDTO, 3}, {unix.SYS_SENDMSG, 2}, {unix.SYS_SENDMMSG, 3}} {
		filter = append(filter,
			unix.SockFilter{Code: ifEqual, Jf: 4, K: send.call},
			unix.SockFilter{Code: load, K: argument(send.flags)},
			unix.SockFilter{Code: ifAnyBit, Jf: 1, K: unix.MSG_FASTOPEN},
			unix.SockFilter{Code: answer, K: refuse},
			unix.SockFilter{Code: answer, K: unix.SECCOMP_RET_ALLOW})
	}
	return append(filter, unix.SockFilter{Code: answer, K: unix.SECCOMP_RET_ALLOW}), nil
}
