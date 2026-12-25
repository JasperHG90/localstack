package main

import (
	"log"
	"os"
	"os/exec"
	"runtime"
	"unsafe"

	"golang.org/x/sys/unix"
)

// fault is an answer to one system call: a value, or an errno.
type fault struct {
	call  uint32
	value int64
	errno unix.Errno
}

var faults = map[string]fault{
	"landlock-missing": {call: unix.SYS_LANDLOCK_CREATE_RULESET, errno: unix.ENOSYS},
	"landlock-3":       {call: unix.SYS_LANDLOCK_CREATE_RULESET, value: 3},
	"seccomp-refused":  {call: unix.SYS_SECCOMP, errno: unix.EINVAL},
}

// The kernel's struct seccomp_notif and seccomp_notif_resp.
type (
	notification struct {
		id         uint64
		pid, flags uint32
		data       [64]byte
	}
	response struct {
		id    uint64
		value int64
		errno int32
		flags uint32
	}
)

// kernel runs a program whose calls of one system call are answered here instead
// of by the kernel, so that a test can show an older kernel than its own.
func kernel(name string, command []string) {
	f, ok := faults[name]
	if !ok {
		log.Fatalf("unknown fault %s", name)
	}
	// The filter holds for this thread and the programs it starts.
	runtime.LockOSThread()
	filter := []unix.SockFilter{
		{Code: unix.BPF_LD | unix.BPF_W | unix.BPF_ABS, K: 0},
		{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, Jf: 1, K: f.call},
		{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_USER_NOTIF},
		{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_ALLOW},
	}
	program := unix.SockFprog{Len: uint16(len(filter)), Filter: &filter[0]}
	check(unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
	listener, _, errno := unix.Syscall(unix.SYS_SECCOMP, unix.SECCOMP_SET_MODE_FILTER, unix.SECCOMP_FILTER_FLAG_NEW_LISTENER, uintptr(unsafe.Pointer(&program)))
	if errno != 0 {
		log.Fatal(errno)
	}
	go func() {
		for {
			var got notification
			if _, _, errno := unix.Syscall(unix.SYS_IOCTL, listener, unix.SECCOMP_IOCTL_NOTIF_RECV, uintptr(unsafe.Pointer(&got))); errno != 0 {
				continue
			}
			answer := response{id: got.id, value: f.value, errno: -int32(f.errno)}
			unix.Syscall(unix.SYS_IOCTL, listener, unix.SECCOMP_IOCTL_NOTIF_SEND, uintptr(unsafe.Pointer(&answer)))
		}
	}()
	cmd := exec.Command(command[0], command[1:]...)
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	if err := cmd.Run(); err != nil {
		log.Print(err)
		os.Exit(1)
	}
}
