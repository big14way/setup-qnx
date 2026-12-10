/* Tests for ringbuf, printed as TAP. The threaded test passes bytes between a
 * writer and a reader thread through a condition variable, so it exercises the
 * target's scheduler and pthread implementation, not only the arithmetic. */
#include "ringbuf.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/utsname.h>

static int test_number;
static int failures;

static void check(int ok, const char *name)
{
    test_number++;
    if (!ok) {
        failures++;
    }
    printf("%s %d - %s\n", ok ? "ok" : "not ok", test_number, name);
}

static void test_basics(void)
{
    ringbuf_t rb;
    char out[8] = {0};

    check(ringbuf_init(&rb, 4) == 0, "init with capacity 4");
    check(ringbuf_used(&rb) == 0 && ringbuf_space(&rb) == 4, "new buffer is empty");
    check(ringbuf_write(&rb, "abc", 3) == 3, "write 3 bytes");
    check(ringbuf_write(&rb, "defg", 4) == 1, "write stops when full");
    check(ringbuf_read(&rb, out, 8) == 4 && memcmp(out, "abcd", 4) == 0, "read returns bytes in order");
    check(ringbuf_read(&rb, out, 1) == 0, "read from empty returns 0");
    ringbuf_free(&rb);
    check(ringbuf_init(NULL, 4) == -1 && ringbuf_init(&rb, 0) == -1, "init rejects bad arguments");
}

static void test_wraparound(void)
{
    ringbuf_t rb;
    char out[8] = {0};
    int ok = 1;
    int i;

    ringbuf_init(&rb, 5);
    for (i = 0; i < 100; i++) {
        char in[3] = {(char)('a' + i % 26), (char)('A' + i % 26), (char)('0' + i % 10)};
        ok = ok && ringbuf_write(&rb, in, 3) == 3;
        ok = ok && ringbuf_read(&rb, out, 3) == 3 && memcmp(in, out, 3) == 0;
    }
    check(ok, "100 writes and reads across the wrap point");
    ringbuf_free(&rb);
}

/* Push random-sized chunks through a large buffer. */
static void test_random_chunks(void)
{
    static char in[60000];
    static char out[60000];
    ringbuf_t rb;
    size_t largest = 0;
    int ok = 1;
    int i;

    for (i = 0; i < (int)sizeof(in); i++) {
        in[i] = (char)(i * 31 + 7);
    }
    printf("# RAND_MAX is %d here\n", RAND_MAX);
    ringbuf_init(&rb, 65536);
    srand(1);
    for (i = 0; i < 200; i++) {
        size_t n = (size_t)rand() % sizeof(in) + 1;
        if (n > largest) {
            largest = n;
        }
        ok = ok && ringbuf_write(&rb, in, n) == n;
        ok = ok && ringbuf_read(&rb, out, n) == n && memcmp(in, out, n) == 0;
    }
    check(ok, "200 random-sized chunks pass through intact");
    check(largest > 40000, "the random chunks include large ones (over 40000 bytes)");
    ringbuf_free(&rb);
}

#define TOTAL 20000

static ringbuf_t shared;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;

static void *writer(void *arg)
{
    int sent = 0;
    (void)arg;
    while (sent < TOTAL) {
        unsigned char byte = (unsigned char)(sent % 251);
        pthread_mutex_lock(&lock);
        while (ringbuf_space(&shared) == 0) {
            pthread_cond_wait(&changed, &lock);
        }
        ringbuf_write(&shared, &byte, 1);
        sent++;
        pthread_cond_signal(&changed);
        pthread_mutex_unlock(&lock);
    }
    return NULL;
}

static void test_threads(void)
{
    pthread_t thread;
    int received = 0;
    int in_order = 1;

    ringbuf_init(&shared, 16);
    check(pthread_create(&thread, NULL, writer, NULL) == 0, "start a writer thread");
    while (received < TOTAL) {
        unsigned char byte;
        pthread_mutex_lock(&lock);
        while (ringbuf_used(&shared) == 0) {
            pthread_cond_wait(&changed, &lock);
        }
        ringbuf_read(&shared, &byte, 1);
        pthread_cond_signal(&changed);
        pthread_mutex_unlock(&lock);
        in_order = in_order && byte == (unsigned char)(received % 251);
        received++;
    }
    pthread_join(thread, NULL);
    check(in_order, "20000 bytes cross between two threads in order");
    check(ringbuf_used(&shared) == 0, "buffer is empty after the threads finish");
    ringbuf_free(&shared);
}

int main(void)
{
    struct utsname name;

    if (uname(&name) == 0) {
        printf("# running on %s %s %s\n", name.sysname, name.release, name.machine);
    }
    test_basics();
    test_wraparound();
    test_random_chunks();
    test_threads();
    printf("1..%d\n", test_number);
    return failures == 0 ? 0 : 1;
}
