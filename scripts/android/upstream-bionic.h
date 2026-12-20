/* Declarations for static Bionic. No modifications to upstream source files. */
#if defined(__ANDROID__) && !defined(__ASSEMBLER__)
#include <signal.h>
#include <string.h>
#include <glob.h>
#if __ANDROID_API__ < 28
int glob(const char *, int, int (*)(const char *, int), glob_t *);
void globfree(glob_t *);
#else
/* Preserve the upstream fallback without colliding with Bionic's symbol. */
#define strchrnul bb_upstream_strchrnul
#endif
/* Bionic has no sigisemptyset(). */
static inline int sigisemptyset(const sigset_t *set)
{
    static const sigset_t empty;
    return memcmp(set, &empty, sizeof(*set)) == 0;
}
#ifdef __i386__
/* Keep libc declarations on the Android i386 ABI. */
#define FAST_FUNC
#endif
#endif
