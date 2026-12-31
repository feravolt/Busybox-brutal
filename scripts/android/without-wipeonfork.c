/* Run one native Android binary on Linux with the madvise behavior of
 * kernels predating MADV_WIPEONFORK. Requires libseccomp-dev on the host.
 * Licensed under GPLv2. */
#include <errno.h>
#include <seccomp.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	scmp_filter_ctx ctx;
	int rc;

	if (argc < 2) {
		fprintf(stderr, "usage: %s /path/to/busybox [arguments...]\n", argv[0]);
		return 2;
	}
	ctx = seccomp_init(SCMP_ACT_ALLOW);
	if (!ctx)
		return 2;
#if defined(__x86_64__)
	rc = seccomp_arch_add(ctx, SCMP_ARCH_X86);
#elif defined(__aarch64__)
	rc = seccomp_arch_add(ctx, SCMP_ARCH_ARM);
#else
	rc = 0;
#endif
	if (rc || seccomp_rule_add(ctx, SCMP_ACT_ERRNO(EINVAL), SCMP_SYS(madvise),
			1, SCMP_A2(SCMP_CMP_EQ, MADV_WIPEONFORK)) || seccomp_load(ctx)) {
		fprintf(stderr, "cannot install the MADV_WIPEONFORK test filter\n");
		return 2;
	}
	seccomp_release(ctx);
	if (madvise(NULL, 0, MADV_WIPEONFORK) != -1 || errno != EINVAL) {
		fprintf(stderr, "expected EINVAL for MADV_WIPEONFORK\n");
		return 2;
	}
	execvp(argv[1], argv + 1);
	perror(argv[1]);
	return 2;
}
