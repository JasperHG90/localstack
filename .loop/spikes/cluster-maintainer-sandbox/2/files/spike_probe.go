//go:build grafeo

package main

/*
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdlib.h>
#include <unistd.h>

// A thread Go does not know, started before the limits, that tries a file when told.
static int go_on[2], answer[2];
static char *target;
static void *foreign(void *unused) {
	char c; int e = 0;
	if (read(go_on[0], &c, 1) != 1) return 0;
	int fd = open(target, O_RDONLY);
	if (fd < 0) e = errno; else close(fd);
	(void)!write(answer[1], &e, sizeof e);
	return 0;
}
static int foreign_start(char *path) {
	pthread_t t; target = path;
	if (pipe(go_on) || pipe(answer)) return -1;
	return pthread_create(&t, 0, foreign, 0);
}
static int foreign_try(void) {
	int e = -1; char c = 1;
	(void)!write(go_on[1], &c, 1);
	(void)!read(answer[0], &e, sizeof e);
	return e;
}
*/
import "C"

import "syscall"

func foreignStart(path string) int { return int(C.foreign_start(C.CString(path))) }
func foreignTry() syscall.Errno    { return syscall.Errno(C.foreign_try()) }
