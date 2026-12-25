//go:build grafeo

// Spike for cluster-maintainer-sandbox risk 2. The parent test starts this same binary
// as a child per case. The child limits itself, then uses the memory code of PR 23.
//
// Built in golang:1.27-trixie on arm64, with this file and spike_probe.go added to PR 23's
// cluster-agent, after go get kernel.org/pub/linux/libs/security/libcap/psx@v1.2.78:
//
//	CGO_LDFLAGS=-L/w/lib go test -c -buildvcs=false -trimpath -tags grafeo,netgo,osusergo -o /w/lib/cluster-agent.test .
//
// /w/lib/libgrafeo_c.so comes from the release asset
// grafeo-c-v0.6.4-aarch64-unknown-linux-gnu-all.tar.gz, sha256
// c16c89e588acfa56affb1dc64c9dd4a1bb718a0e032773481c3b0152be5ab80f.
package main

import (
	"bufio"
	"context"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"syscall"
	"testing"
	"time"
	"unsafe"

	"golang.org/x/sys/unix"
	"kernel.org/pub/linux/libs/security/libcap/psx"
)

const forbidden = "/etc/passwd"

func must(t *testing.T, what string, err error) {
	t.Helper()
	if err != nil {
		t.Fatalf("%s: %v", what, err)
	}
}

// limit leaves the whole process read-write on dir only, and refuses execve and execveat.
// how is tsync (the kernel reaches every thread) or psx (libpsx signals every thread,
// what go-landlock does below Landlock ABI 8).
func limit(t *testing.T, how, dir string) {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	abi, _, e := syscall.Syscall(unix.SYS_LANDLOCK_CREATE_RULESET, 0, 0, unix.LANDLOCK_CREATE_RULESET_VERSION)
	if e != 0 {
		t.Fatal("landlock:", e)
	}
	// The 16 file rights of ABI 5. Handling them all denies them all outside dir.
	attr := unix.LandlockRulesetAttr{Access_fs: 1<<16 - 1}
	fd, _, e := syscall.Syscall(unix.SYS_LANDLOCK_CREATE_RULESET, uintptr(unsafe.Pointer(&attr)), 8, 0)
	if e != 0 {
		t.Fatal("ruleset:", e)
	}
	parent, err := unix.Open(dir, unix.O_PATH|unix.O_CLOEXEC, 0)
	must(t, "open dir", err)
	rule := unix.LandlockPathBeneathAttr{Allowed_access: attr.Access_fs &^ unix.LANDLOCK_ACCESS_FS_EXECUTE, Parent_fd: int32(parent)}
	if _, _, e = syscall.Syscall6(unix.SYS_LANDLOCK_ADD_RULE, fd, unix.LANDLOCK_RULE_PATH_BENEATH, uintptr(unsafe.Pointer(&rule)), 0, 0, 0); e != 0 {
		t.Fatal("rule:", e)
	}
	if how == "psx" {
		// libpsx lists /proc/PID/task after each call, and kills the process when it cannot.
		tasks, err := unix.Open(fmt.Sprintf("/proc/%d/task", os.Getpid()), unix.O_PATH|unix.O_CLOEXEC, 0)
		must(t, "open task", err)
		rule := unix.LandlockPathBeneathAttr{Allowed_access: unix.LANDLOCK_ACCESS_FS_READ_DIR, Parent_fd: int32(tasks)}
		if _, _, e = syscall.Syscall6(unix.SYS_LANDLOCK_ADD_RULE, fd, unix.LANDLOCK_RULE_PATH_BENEATH, uintptr(unsafe.Pointer(&rule)), 0, 0, 0); e != 0 {
			t.Fatal("task rule:", e)
		}
		unix.Close(tasks)
	}
	_, _, all := syscall.AllThreadsSyscall(unix.SYS_PRCTL, unix.PR_SET_NO_NEW_PRIVS, 1, 0)
	t.Logf("landlock abi %d, Go's own AllThreadsSyscall with cgo: %v", abi, all)
	switch how {
	case "tsync":
		must(t, "no_new_privs", unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
		const landlockTsync = 1 << 3
		_, _, e = syscall.Syscall(unix.SYS_LANDLOCK_RESTRICT_SELF, fd, landlockTsync, 0)
	case "psx":
		if _, _, e = psx.Syscall6(unix.SYS_PRCTL, unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0, 0); e != 0 {
			t.Fatal("psx no_new_privs:", e)
		}
		_, _, e = psx.Syscall3(unix.SYS_LANDLOCK_RESTRICT_SELF, fd, 0, 0)
	}
	if e != 0 {
		t.Fatal("restrict:", e)
	}
	unix.Close(int(fd))
	unix.Close(parent)

	arch := map[string]uint32{"arm64": unix.AUDIT_ARCH_AARCH64, "amd64": unix.AUDIT_ARCH_X86_64, "riscv64": unix.AUDIT_ARCH_RISCV64}[runtime.GOARCH]
	filter := []unix.SockFilter{
		{Code: unix.BPF_LD | unix.BPF_W | unix.BPF_ABS, K: 4},
		{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, K: arch, Jt: 1},
		{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_KILL_PROCESS},
		{Code: unix.BPF_LD | unix.BPF_W | unix.BPF_ABS, K: 0},
		{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, K: unix.SYS_EXECVE, Jt: 2},
		{Code: unix.BPF_JMP | unix.BPF_JEQ | unix.BPF_K, K: unix.SYS_EXECVEAT, Jt: 1},
		{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_ALLOW},
		{Code: unix.BPF_RET | unix.BPF_K, K: unix.SECCOMP_RET_ERRNO | uint32(unix.EPERM)},
	}
	prog := unix.SockFprog{Len: uint16(len(filter)), Filter: &filter[0]}
	if r, _, e := syscall.Syscall(unix.SYS_SECCOMP, unix.SECCOMP_SET_MODE_FILTER, unix.SECCOMP_FILTER_FLAG_TSYNC, uintptr(unsafe.Pointer(&prog))); e != 0 || r != 0 {
		t.Fatal("seccomp:", r, e)
	}
}

func spikeEnv() (order, how, dir string) {
	return os.Getenv("SPIKE_ORDER"), os.Getenv("SPIKE_HOW"), os.Getenv("SPIKE_DIR")
}

func bulk(t *testing.T, m *Memory, tag string, n int) {
	t.Helper()
	for i := 0; i < 5; i++ {
		must(t, "bulk write", m.graph.write(map[string]any{"tag": tag, "pad": strings.Repeat("x", 200)},
			fmt.Sprintf(`UNWIND range(1, %d) AS i CREATE (:Bulk {tag: $tag, i: i, pad: $pad})`, n/5)))
	}
}

func count(t *testing.T, m *Memory, tag string, want int) {
	t.Helper()
	var rows []struct {
		N, S float64
	}
	must(t, "count", m.graph.read(`MATCH (b:Bulk {tag: $tag}) RETURN count(b) AS n, sum(b.i) AS s`, map[string]any{"tag": tag}, &rows))
	if len(rows) != 1 || int(rows[0].N) != want {
		t.Fatalf("bulk %s: want %d, got %+v", tag, want, rows)
	}
}

func fact(t *testing.T, m *Memory, text, job string) {
	t.Helper()
	ctx := context.WithValue(context.Background(), taskKey{}, &memoryTask{session: "spike/" + job})
	_, err := m.remember(ctx, rememberInput{Text: text, Evidence: "a log line", About: []string{job}})
	must(t, "remember "+job, err)
}

func wantFact(t *testing.T, m *Memory, job string) {
	t.Helper()
	out, err := m.recall(context.Background(), recallInput{Query: "what", About: job})
	must(t, "recall "+job, err)
	if facts, _ := out.([]Fact); len(facts) != 1 {
		t.Fatalf("%s: %+v", job, out)
	}
}

func threadNames(pid string) string {
	names := map[string]int{}
	comms, _ := filepath.Glob("/proc/" + pid + "/task/*/comm")
	for _, c := range comms {
		b, _ := os.ReadFile(c)
		names[strings.TrimSpace(string(b))]++
	}
	var out []string
	for n, c := range names {
		out = append(out, fmt.Sprintf("%s:%d", n, c))
	}
	sort.Strings(out)
	return strings.Join(out, " ")
}

const rows = 100000

// TestSpikeChild sorts first, so the memory tests of the PR then run in the same
// limited process.
func TestSpikeChild(t *testing.T) {
	order, how, dir := spikeEnv()
	if order == "" {
		t.Skip("child only")
	}
	if foreignStart(forbidden) != 0 {
		t.Fatal("foreign thread")
	}
	if order == "before" || order == "reread" {
		limit(t, how, dir)
	}
	m := openTest(t, dir)
	if order == "reread" {
		wantFact(t, m, "job:one")
		wantFact(t, m, "job:two")
		wantFact(t, m, "job:three")
		count(t, m, "one", rows)
		count(t, m, "two", rows)
		return
	}
	// Grafeo starts its checkpoint thread only at 256 MiB of log. Start it now, so that
	// the limits meet a live thread of its own, and so that it writes under them.
	db := m.graph.(grafeoGraph).db
	must(t, "triggers", db.SetCheckpointTriggers(200*time.Millisecond, 1<<20))
	fact(t, m, "one is short of memory", "job:one")
	bulk(t, m, "one", rows)
	count(t, m, "one", rows)
	if order == "after" {
		names := threadNames("self")
		t.Log("threads when the limits land:", names)
		if !strings.Contains(names, "grafeo") {
			t.Error("no thread of Grafeo's own is alive")
		}
		limit(t, how, dir)
	}
	limited := uint64(time.Now().Unix())

	_, readErr := os.ReadFile(forbidden)
	foreignErr := foreignTry()
	pid, execErr := syscall.ForkExec("/bin/true", []string{"true"}, nil)
	if execErr == nil {
		syscall.Wait4(pid, nil, 0, nil)
	}
	outside, outsideErr := openGraph("/tmp/outside.grafeo")
	if outsideErr == nil {
		outside.close()
	}
	t.Logf("go read: %v | foreign thread read: %v | exec: %v | grafeo outside: %v", readErr, foreignErr, execErr, outsideErr)
	if order == "none" {
		if readErr != nil || foreignErr != 0 || execErr != nil || outsideErr != nil {
			t.Error("the control was refused something, so the probes prove nothing")
		}
	} else if !os.IsPermission(readErr) || foreignErr != syscall.EACCES || execErr != syscall.EPERM || outsideErr == nil {
		t.Error("the limits let something through")
	}

	fact(t, m, "two has a full disk", "job:two")
	bulk(t, m, "two", rows)
	count(t, m, "two", rows)
	for i := 0; ; i++ {
		status, err := db.CheckpointStatus()
		must(t, "status", err)
		if status.Failures > 0 {
			t.Fatalf("a checkpoint failed: %v", *status.LastError)
		}
		if status.LastCheckpoint != nil && *status.LastCheckpoint > limited {
			t.Logf("Grafeo's own thread wrote a checkpoint %d s after the limits, 0 failures", *status.LastCheckpoint-limited)
			break
		}
		if i == 50 {
			t.Fatal("no checkpoint after the limits")
		}
		time.Sleep(100 * time.Millisecond)
		must(t, "touch", m.SaveMessages("spike", nil))
	}
	usage, err := db.MemoryUsage()
	must(t, "usage", err)
	warnings, err := db.OpenWarnings()
	must(t, "warnings", err)
	t.Logf("Grafeo's memory budget: %d MiB, open warnings: %+v", usage.LimitBytes>>20, warnings)
	must(t, "close", m.graph.close())
	m = openTest(t, dir)
	wantFact(t, m, "job:one")
	wantFact(t, m, "job:two")
	count(t, m, "one", rows)
	count(t, m, "two", rows)
	fact(t, m, "three has an old certificate", "job:three")

	fmt.Println("SPIKE READY")
	bufio.NewReader(os.Stdin).ReadString('\n')
}

func child(t *testing.T, run, order, how, dir string) (*exec.Cmd, io.WriteCloser, *bufio.Reader) {
	c := exec.Command("/proc/self/exe", "-test.v", "-test.count=1", "-test.run", run)
	c.Env = append(os.Environ(), "SPIKE_ORDER="+order, "SPIKE_HOW="+how, "SPIKE_DIR="+dir, "TMPDIR="+dir, "RUST_BACKTRACE=1")
	in, _ := c.StdinPipe()
	out, _ := c.StdoutPipe()
	c.Stderr = c.Stdout
	must(t, "start", c.Start())
	return c, in, bufio.NewReader(out)
}

func until(t *testing.T, r *bufio.Reader, mark string) (string, bool) {
	var all strings.Builder
	for {
		line, err := r.ReadString('\n')
		all.WriteString(line)
		if strings.Contains(line, mark) {
			return all.String(), true
		}
		if err != nil {
			return all.String(), false
		}
	}
}

// filters lists how many seccomp filters each thread of a process has.
func filters(pid string) map[string]int {
	seen := map[string]int{}
	files, _ := filepath.Glob("/proc/" + pid + "/task/*/status")
	for _, f := range files {
		b, _ := os.ReadFile(f)
		key := ""
		for _, line := range strings.Split(string(b), "\n") {
			if strings.HasPrefix(line, "Seccomp_filters:") || strings.HasPrefix(line, "NoNewPrivs:") {
				key += strings.Join(strings.Fields(line), "") + " "
			}
		}
		seen[key]++
	}
	return seen
}

const prTests = "^(TestSpikeChild|TestRememberAndRecall|TestAConversationSurvivesARestart)$"

func TestSpike(t *testing.T) {
	for _, c := range []struct{ order, how string }{{"none", "none"}, {"before", "tsync"}, {"after", "tsync"}, {"before", "psx"}, {"after", "psx"}} {
		t.Run(c.order+"-"+c.how, func(t *testing.T) {
			start := time.Now()
			dir, err := os.MkdirTemp("/data", "spike")
			must(t, "dir", err)
			defer os.RemoveAll(dir)
			cmd, in, out := child(t, prTests, c.order, c.how, dir)
			text, ok := until(t, out, "SPIKE READY")
			if !ok {
				t.Fatalf("the child failed: %v\n%s", cmd.Wait(), text)
			}
			pid := fmt.Sprint(cmd.Process.Pid)
			got := filters(pid)
			t.Logf("threads: %s\nparent %v\nchild %v", threadNames(pid), filters("self"), got)
			if len(got) != 1 {
				t.Errorf("threads differ in their limits: %v", got)
			}
			io.WriteString(in, "\n")
			rest, _ := until(t, out, "never")
			t.Logf("%s%s", text, rest)
			if err := cmd.Wait(); err != nil || strings.Count(rest, "--- PASS") != 3 {
				t.Errorf("child: %v", err)
			}

			// A program killed with its graph open, then started again under the limits.
			dir2, err := os.MkdirTemp("/data", "kill")
			must(t, "dir", err)
			defer os.RemoveAll(dir2)
			cmd, _, out = child(t, "^TestSpikeChild$", c.order, c.how, dir2)
			if text, ok = until(t, out, "SPIKE READY"); !ok {
				t.Fatalf("the child to kill failed: %v\n%s", cmd.Wait(), text)
			}
			cmd.Process.Kill()
			cmd.Wait()
			how := c.how
			if how == "none" {
				how = "tsync"
			}
			cmd, _, out = child(t, "^TestSpikeChild$", "reread", how, dir2)
			text, _ = until(t, out, "never")
			if err := cmd.Wait(); err != nil || !strings.Contains(text, "--- PASS: TestSpikeChild") {
				t.Errorf("after a kill: %v\n%s", err, text)
			} else {
				t.Logf("read back after a kill, in a new limited process")
			}
			t.Logf("case took %v", time.Since(start).Round(time.Millisecond))
		})
	}
}
