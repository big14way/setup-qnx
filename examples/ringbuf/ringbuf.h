/* A fixed-size single-producer, single-consumer byte ring buffer. */
#ifndef RINGBUF_H
#define RINGBUF_H

#include <stddef.h>

typedef struct {
    unsigned char *data;
    size_t capacity; /* usable bytes; one slot is kept empty */
    size_t head;     /* next write position */
    size_t tail;     /* next read position */
} ringbuf_t;

int ringbuf_init(ringbuf_t *rb, size_t capacity);
void ringbuf_free(ringbuf_t *rb);
size_t ringbuf_used(const ringbuf_t *rb);
size_t ringbuf_space(const ringbuf_t *rb);
size_t ringbuf_write(ringbuf_t *rb, const void *src, size_t len);
size_t ringbuf_read(ringbuf_t *rb, void *dst, size_t len);

#endif
