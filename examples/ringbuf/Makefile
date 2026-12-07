# Builds natively by default. For QNX 8.0: make CC="qcc -Vgcc_ntox86_64"
CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra

test_ringbuf: ringbuf.c test_ringbuf.c ringbuf.h
	$(CC) $(CFLAGS) -o $@ ringbuf.c test_ringbuf.c

.PHONY: check clean
check: test_ringbuf
	./test_ringbuf

clean:
	rm -f test_ringbuf
