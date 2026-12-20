/* vi: set sw=4 ts=4: */
/*
 * tac implementation for busybox
 * tac - concatenate and print files in reverse
 *
 * Copyright (C) 2003  Yang Xiaopeng  <yxp at hanwang.com.cn>
 * Copyright (C) 2007  Natanael Copa  <natanael.copa@gmail.com>
 * Copyright (C) 2007  Tito Ragusa    <farmatito@tiscali.it>
 *
 * Licensed under GPLv2, see file LICENSE in this source tree.
 */
/* Based on Yang Xiaopeng's (yxp at hanwang.com.cn) patch
 * http://www.uclibc.org/lists/busybox/2003-July/008813.html
 */
//config:config TAC
//config:	bool "tac (4.1 kb)"
//config:	default y
//config:	help
//config:	tac is used to concatenate and print files in reverse.

//applet:IF_TAC(APPLET_NOEXEC(tac, tac, BB_DIR_USR_BIN, BB_SUID_DROP, tac))

//kbuild:lib-$(CONFIG_TAC) += tac.o

//usage:#define tac_trivial_usage
//usage:	"[FILE]..."
//usage:#define tac_full_usage "\n\n"
//usage:	"Concatenate FILEs and print them in reverse"

#include "libbb.h"

/* This is a NOEXEC applet. Be very careful! */

struct lstring {
	struct lstring *next;
	size_t size;
	char buf[];
};

int tac_main(int argc, char **argv) MAIN_EXTERNALLY_VISIBLE;
int tac_main(int argc UNUSED_PARAM, char **argv)
{
	char **name;
	FILE *f;
	struct lstring *list = NULL;
	char *buf = NULL;
	size_t capacity = 0;
	int retval = EXIT_SUCCESS;

#if ENABLE_DESKTOP
/* tac from coreutils 6.9 supports:
       -b, --before
              attach the separator before instead of after
       -r, --regex
              interpret the separator as a regular expression
       -s, --separator=STRING
              use STRING as the separator instead of newline
We support none, but at least we will complain or handle "--":
*/
	getopt32(argv, "");
	argv += optind;
#else
	argv++;
#endif
	if (!*argv)
		*--argv = (char *)"-";
	/* We will read from last file to first */
	name = argv;
	while (*name)
		name++;

	do {
		ssize_t len;

		name--;
		f = fopen_or_warn_stdin(*name);
		if (f == NULL) {
			/* error message is printed by fopen_or_warn_stdin */
			retval = EXIT_FAILURE;
			continue;
		}

		/* getline preserves embedded NULs and reuses its scratch buffer.
		 * Store each record and its link in a single allocation. */
		while ((len = getline(&buf, &capacity, f)) >= 0) {
			struct lstring *line = xmalloc(sizeof(*line) + len);

			line->size = len;
			memcpy(line->buf, buf, len);
			line->next = list;
			list = line;
		}
		/* Bionic can leave errno set after a successful stdio call. */
		if (ferror(f) || !feof(f)) {
			bb_simple_perror_msg(*name);
			retval = EXIT_FAILURE;
		}
		fclose_if_not_stdin(f);
	} while (name != argv);
	free(buf);

	while (list) {
		struct lstring *line = list;
		list = line->next;
		if (fwrite(line->buf, 1, line->size, stdout) != line->size)
			bb_simple_perror_msg_and_die(bb_msg_write_error);
		if (ENABLE_FEATURE_CLEAN_UP)
			free(line);
	}
	fflush_stdout_and_exit(retval);
}
