/* Android NDK r30's static arc4random aborts when the kernel rejects
 * MADV_WIPEONFORK. Ask Bionic for fresh kernel entropy on each call, so
 * there is no userspace random state to duplicate across fork().
 * Licensed under GPLv2. */
#include <stdint.h>
#include <stdlib.h>
#include <sys/random.h>

/* The static NDK library provides getentropy even below API 28. */
#if __ANDROID_API__ < 28
int getentropy(void *, size_t);
#endif

void __wrap_arc4random_buf(void *buf, size_t len)
{
	unsigned char *p = buf;

	while (len) {
		/* getentropy accepts at most 256 bytes and fills the whole buffer. */
		size_t n = len > 256 ? 256 : len;
		if (getentropy(p, n) != 0)
			abort();
		p += n;
		len -= n;
	}
}

/* Bionic's arc4random_uniform also draws from arc4random. */
uint32_t __wrap_arc4random(void)
{
	uint32_t v;
	__wrap_arc4random_buf(&v, sizeof(v));
	return v;
}
