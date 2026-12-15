#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif

#include "capture_emit.h"

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <netinet/in.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MONTRICS_CAPTURE_DEFAULT_PORT 9881

static _Atomic uint64_t seq_counter;
static _Atomic int sock_fd = -1;
static _Atomic int cached_pid;

static unsigned short resolve_port(void)
{
    const char *value = getenv("MONTRICS_CAPTURE_PORT");
    char *end = NULL;
    long port;

    if (value == NULL || value[0] == '\0')
        return MONTRICS_CAPTURE_DEFAULT_PORT;

    errno = 0;
    port = strtol(value, &end, 10);
    if (errno != 0 || end == value || *end != '\0' ||
        port < 1 || port > 65535)
        return MONTRICS_CAPTURE_DEFAULT_PORT;

    return (unsigned short)port;
}

static int create_connected_socket(void)
{
    struct sockaddr_in addr;
    int fd;
    int flags;

    fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0)
        return -1;

    flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0) {
        close(fd);
        return -1;
    }

    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(resolve_port());
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }

    return fd;
}

static int ensure_socket(int *pid_out)
{
    int fd = atomic_load_explicit(&sock_fd, memory_order_relaxed);

    if (fd < 0) {
        int new_fd = create_connected_socket();
        int expected = -1;

        if (new_fd < 0)
            return -1;

        /* Publish pid before the fd so losers of the CAS can read it. */
        atomic_store_explicit(&cached_pid, (int)getpid(), memory_order_relaxed);
        if (!atomic_compare_exchange_strong_explicit(
                &sock_fd, &expected, new_fd,
                memory_order_relaxed, memory_order_relaxed)) {
            close(new_fd);
            fd = expected;
            if (fd < 0)
                return -1;
        } else {
            fd = new_fd;
        }
    }

    *pid_out = atomic_load_explicit(&cached_pid, memory_order_relaxed);
    if (*pid_out == 0)
        return -1;
    return fd;
}

void montrics_capture_emit(void)
{
    char buf[128];
    struct timespec ts;
    uint64_t seq;
    uint64_t t_ns;
    int pid;
    int fd;
    int len;

    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0)
        return;

    fd = ensure_socket(&pid);
    if (fd < 0)
        return;

    seq = atomic_fetch_add_explicit(&seq_counter, 1, memory_order_relaxed) + 1;
    t_ns = (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;

    len = snprintf(buf, sizeof(buf),
                   "{\"pid\":%d,\"seq\":%" PRIu64 ",\"t_ns\":%" PRIu64 "}",
                   pid, seq, t_ns);
    if (len < 0 || (size_t)len >= sizeof(buf))
        return;

    /* Best-effort: discard any send error on the non-blocking,
     * connected UDP socket. */
    (void)send(fd, buf, (size_t)len, 0);
}