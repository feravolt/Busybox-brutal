/* matchpathcon  -  get the default security context for the specified
 *                  path from the file contexts configuration.
 *                  based on libselinux-1.32
 * Port to busybox: KaiGai Kohei <kaigai@kaigai.gr.jp>
 *
 * Licensed under GPLv2, see file LICENSE in this source tree.
 */
//config:config MATCHPATHCON
//config:	bool "matchpathcon (6.1 kb)"
//config:	default n
//config:	depends on SELINUX || ANDROID_TOYBOX
//config:	help
//config:	Enable support to get default security context of the
//config:	specified path from the file contexts configuration.

//applet:IF_MATCHPATHCON(APPLET(matchpathcon, BB_DIR_USR_SBIN, BB_SUID_DROP))

//kbuild:lib-$(CONFIG_MATCHPATHCON) += matchpathcon.o

//usage:#define matchpathcon_trivial_usage
//usage:       "[-n] [-N] [-f file_contexts_file] [-p prefix] [-V]"
//usage:#define matchpathcon_full_usage "\n\n"
//usage:       "	-n	Don't display path"
//usage:     "\n	-N	Don't use translations"
//usage:     "\n	-f	Use alternate file_context file"
//usage:     "\n	-p	Use prefix to speed translations"
//usage:     "\n	-V	Verify file context on disk matches defaults"

#include "libbb.h"
#if ENABLE_ANDROID_TOYBOX
# include <selinux/android.h>
# include <selinux/label.h>
#endif

static int print_matchpathcon(char *path, int noprint)
{
	char *buf;
	int rc = matchpathcon(path, 0, &buf);
	if (rc < 0) {
		bb_perror_msg("matchpathcon(%s) failed", path);
		return 1;
	}
	if (!noprint)
		printf("%s\t%s\n", path, buf);
	else
		puts(buf);

	freecon(buf);
	return 0;
}

#define OPT_NOT_PRINT   (1<<0)  /* -n */
#define OPT_NOT_TRANS   (1<<1)  /* -N */
#define OPT_FCONTEXT    (1<<2)  /* -f */
#define OPT_PREFIX      (1<<3)  /* -p */
#define OPT_VERIFY      (1<<4)  /* -V */

int matchpathcon_main(int argc, char **argv) MAIN_EXTERNALLY_VISIBLE;
int matchpathcon_main(int argc UNUSED_PARAM, char **argv)
{
	int error = 0;
	unsigned opts;
	char *fcontext, *prefix, *path;

	opts = getopt32(argv, "^"
			"nNf:p:V"
			"\0"
			"-1" /* at least one param reqd */
			":?:f--p:p--f" /* mutually exclusive */
			, &fcontext, &prefix
	);
	argv += optind;

#if ENABLE_ANDROID_TOYBOX
	/* The platform merges contexts from several partitions. The optional
	 * prefix is only a loading optimization for the single-file backend. */
	if (!(opts & OPT_FCONTEXT)) {
		struct selabel_handle *handle = selinux_android_file_context_handle();

		if (!handle)
			bb_simple_perror_msg_and_die("Android file contexts");
		while ((path = *argv++) != NULL) {
			char *expected, *actual;
			struct stat st;
			mode_t mode = lstat(path, &st) == 0 ? st.st_mode : 0;

			if (selabel_lookup_raw(handle, &expected, path, mode) < 0) {
				bb_perror_msg("%s", path);
				error = 1;
				continue;
			}
			if (!(opts & OPT_VERIFY)) {
				if (!(opts & OPT_NOT_PRINT))
					printf("%s\t", path);
				puts(expected);
			} else if (lgetfilecon_raw(path, &actual) < 0) {
				bb_perror_msg("%s", path);
				error = 1;
			} else {
				if (strcmp(actual, expected) == 0)
					printf("%s verified\n", path);
				else {
					printf("%s has context %s, should be %s\n", path, actual, expected);
					error = 1;
				}
				freecon(actual);
			}
			freecon(expected);
		}
		return error;
	}
#endif
	if (opts & OPT_NOT_TRANS) {
		set_matchpathcon_flags(MATCHPATHCON_NOTRANS);
	}
	if (opts & OPT_FCONTEXT) {
		if (matchpathcon_init(fcontext))
			bb_perror_msg_and_die("error while processing %s", fcontext);
	}
	if (opts & OPT_PREFIX) {
		if (matchpathcon_init_prefix(NULL, prefix))
			bb_perror_msg_and_die("error while processing %s", prefix);
	}

	while ((path = *argv++) != NULL) {
		char *con;
		int rc;

		if (!(opts & OPT_VERIFY)) {
			error += print_matchpathcon(path, opts & OPT_NOT_PRINT);
			continue;
		}

		if (selinux_file_context_verify(path, 0)) {
			printf("%s verified\n", path);
			continue;
		}

		if (opts & OPT_NOT_TRANS)
			rc = lgetfilecon_raw(path, &con);
		else
			rc = lgetfilecon(path, &con);

		if (rc >= 0) {
			printf("%s has context %s, should be ", path, con);
			error += print_matchpathcon(path, 1);
			freecon(con);
			continue;
		}
		printf("actual context unknown: "STRERROR_FMT", should be " STRERROR_ERRNO);
		error += print_matchpathcon(path, 1);
	}
	matchpathcon_fini();
	return error;
}
