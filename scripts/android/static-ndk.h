/* The static NDK sysroot includes libc symbols hidden by older API levels. */
#include <sys/cdefs.h>
#undef __ANDROID_NDK__
#if __ANDROID_API__ < 24
#include <grp.h>
__BEGIN_DECLS
int getgrnam_r(const char *, struct group *, char *, size_t, struct group **);
int getgrgid_r(gid_t, struct group *, char *, size_t, struct group **);
__END_DECLS
#endif
#if __ANDROID_API__ < 29
#include <stddef.h>
__BEGIN_DECLS
void *reallocarray(void *, size_t, size_t);
__END_DECLS
#endif
#if __ANDROID_API__ < 26
#include <langinfo.h>
#include <iconv.h>
__BEGIN_DECLS
char *nl_langinfo(nl_item);
iconv_t iconv_open(const char *, const char *);
int iconv_close(iconv_t);
size_t iconv(iconv_t, char **, size_t *, char **, size_t *);
__END_DECLS
#endif
#if __ANDROID_API__ < 28
#include <stdio.h>
__BEGIN_DECLS
char *fgets_unlocked(char *, int, FILE *);
__END_DECLS
#endif
