#include "ringbuf.h"

#include <stdlib.h>
#include <string.h>

int ringbuf_init(ringbuf_t *rb, size_t capacity)
{
    if (rb == NULL || capacity == 0) {
        return -1;
    }
    rb->data = malloc(capacity + 1);
    if (rb->data == NULL) {
        return -1;
    }
    rb->capacity = capacity;
    rb->head = 0;
    rb->tail = 0;
    return 0;
}

void ringbuf_free(ringbuf_t *rb)
{
    if (rb != NULL) {
        free(rb->data);
        rb->data = NULL;
        rb->capacity = 0;
        rb->head = 0;
        rb->tail = 0;
    }
}

size_t ringbuf_used(const ringbuf_t *rb)
{
    size_t size = rb->capacity + 1;
    return (rb->head + size - rb->tail) % size;
}

size_t ringbuf_space(const ringbuf_t *rb)
{
    return rb->capacity - ringbuf_used(rb);
}

size_t ringbuf_write(ringbuf_t *rb, const void *src, size_t len)
{
    size_t size = rb->capacity + 1;
    size_t space = ringbuf_space(rb);
    size_t first;

    if (len > space) {
        len = space;
    }
    first = size - rb->head;
    if (first > len) {
        first = len;
    }
    memcpy(rb->data + rb->head, src, first);
    memcpy(rb->data, (const unsigned char *)src + first, len - first);
    rb->head = (rb->head + len) % size;
    return len;
}

size_t ringbuf_read(ringbuf_t *rb, void *dst, size_t len)
{
    size_t size = rb->capacity + 1;
    size_t used = ringbuf_used(rb);
    size_t first;

    if (len > used) {
        len = used;
    }
    first = size - rb->tail;
    if (first > len) {
        first = len;
    }
    memcpy(dst, rb->data + rb->tail, first);
    memcpy((unsigned char *)dst + first, rb->data, len - first);
    rb->tail = (rb->tail + len) % size;
    return len;
}
