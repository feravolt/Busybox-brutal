/* Android compatibility for the static NDK builds. Licensed under GPLv2. */
#ifndef BB_ANDROID_COMPAT_H
#define BB_ANDROID_COMPAT_H

struct mntent;
int addmntent(FILE *, const struct mntent *);
int pivot_root(const char *, const char *);

/* Bionic's static libc.a supplies these symbols even when the selected
 * API hides the declarations for the device's older shared libc.so.
 * Never rely on this for dynamic binaries. */
#if ENABLE_STATIC
# if __ANDROID_API__ < 24
char *strchrnul(const char *, int);
int lockf(int, int, off_t) __RENAME_IF_FILE_OFFSET64(lockf64);
struct rlimit;
int prlimit(pid_t, int, const struct rlimit *, struct rlimit *);
struct timex;
int adjtimex(struct timex *);
struct ifaddrs;
int getifaddrs(struct ifaddrs **);
void freeifaddrs(struct ifaddrs *);
#  if defined(__USE_FILE_OFFSET64)
int fseeko(FILE *, off_t, int) __RENAME(fseeko64);
off_t ftello(FILE *) __RENAME(ftello64);
#  endif
# endif
# if __ANDROID_API__ < 26
struct passwd;
struct passwd *getpwent(void);
char *hasmntopt(const struct mntent *, const char *);
struct shmid_ds;
struct msqid_ds;
struct sembuf;
int shmget(key_t, size_t, int);
int shmctl(int, int, struct shmid_ds *);
void *shmat(int, const void *, int);
int shmdt(const void *);
int msgget(key_t, int);
int msgctl(int, int, struct msqid_ds *);
int semget(key_t, int, int);
int semctl(int, int, int, ...);
int semop(int, struct sembuf *, size_t);
# endif
# if __ANDROID_API__ < 28
int getlogin_r(char *, size_t);
ssize_t getrandom(void *, size_t, unsigned int);
# endif
# if __ANDROID_API__ < 34
void *memset_explicit(void *, int, size_t);
# endif
#endif

#endif
