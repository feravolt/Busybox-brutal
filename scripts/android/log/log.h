/* AOSP internal diagnostics in a standalone command-line program. */
#include <android/log.h>
#include <stdio.h>
#define LOG_EVENT_STRING(id, msg) ((void)0)
#define ALOGE(...) fprintf(stderr, __VA_ARGS__)
#define LOG_PRI(prio, tag, ...) fprintf(stderr, __VA_ARGS__)
