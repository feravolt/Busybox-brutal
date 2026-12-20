/* vi: set sw=4 ts=4: */
/*
 * Utility routines.
 *
 * Copyright (C) 2005, 2006 Rob Landley <rob@landley.net>
 * Copyright (C) 2004 Erik Andersen <andersen@codepoet.org>
 * Copyright (C) 2001 Matt Krai
 *
 * Licensed under GPLv2 or later, see file LICENSE in this source tree.
 */
#include "libbb.h"

char* FAST_FUNC bb_get_chunk_from_file(FILE *file, size_t *end)
{
	char local[128];
	char *line = local;
	size_t capacity = sizeof(local);
	size_t len = 0;
	int ch;

	/* Both newline and NUL can end a record. Do not read past either
	 * delimiter: callers may mix this routine with other stdio reads. */
	while ((ch = getc(file)) != EOF) {
		if (len == capacity) {
			if (capacity > (SIZE_MAX - 1) / 2)
				bb_die_memory_exhausted();
			capacity *= 2;
			if (line == local) {
				line = xmalloc(capacity);
				memcpy(line, local, sizeof(local));
			} else {
				line = xrealloc(line, capacity);
			}
		}
		line[len++] = ch;
		if (ch == '\0' || (end && ch == '\n'))
			break;
	}
	if (end)
		*end = len;
	if (len == 0)
		return NULL;
	/* Keep retained records (e.g. sort input) compact. Short lines need
	 * one exact allocation, long lines grow geometrically. */
	if (line == local) {
		line = xmalloc(len + 1);
		memcpy(line, local, len);
	} else {
		line = xrealloc(line, len + 1);
	}
	line[len] = '\0';
	return line;
}

/* Get line, including trailing \n if any */
char* FAST_FUNC xmalloc_fgets(FILE *file)
{
	size_t i;

	return bb_get_chunk_from_file(file, &i);
}
/* Get line.  Remove trailing \n */
char* FAST_FUNC xmalloc_fgetline(FILE *file)
{
	size_t i;
	char *c = bb_get_chunk_from_file(file, &i);

	if (i && c[--i] == '\n')
		c[i] = '\0';

	return c;
}

/* Same delimiters as xmalloc_fgetline. A file containing NULs but no
 * newlines must only require space for its longest record, not the file. */
char *FAST_FUNC bb_next_record(struct bb_record_reader *r, FILE *file)
{
	size_t start = r->pos;
	size_t pos = start;

	for (;;) {
		size_t n;
		while (pos < r->end) {
			char c = r->buf[pos];
			if (c == '\n' || c == '\0') {
				r->buf[pos] = '\0';
				r->pos = pos + 1;
				return r->buf + start;
			}
			pos++;
		}
		/* Move a partial record only when refilling the buffer. */
		if (start) {
			pos -= start;
			if (pos)
				memmove(r->buf, r->buf + start, pos);
			start = 0;
		}
		if (pos == r->capacity) {
			if (pos > (SIZE_MAX - 1) / 2)
				bb_die_memory_exhausted();
			r->capacity = pos ? pos * 2 : 16384;
			r->buf = xrealloc(r->buf, r->capacity + 1);
		}
		n = fread(r->buf + pos, 1, r->capacity - pos, file);
		r->end = pos + n;
		if (!n) {
			r->pos = pos;
			r->buf[pos] = '\0';
			return pos ? r->buf : NULL;
		}
	}
}

#if 0
/* GNUism getline() should be faster (not tested) than a loop with fgetc */

/* Get line, including trailing \n if any */
char* FAST_FUNC xmalloc_fgets(FILE *file)
{
	char *res_buf = NULL;
	size_t res_sz;

	if (getline(&res_buf, &res_sz, file) == -1) {
		free(res_buf); /* uclibc allocates a buffer even on EOF. WTF? */
		res_buf = NULL;
	}
//TODO: trimming to res_sz?
	return res_buf;
}
/* Get line.  Remove trailing \n */
char* FAST_FUNC xmalloc_fgetline(FILE *file)
{
	char *res_buf = NULL;
	size_t res_sz;

	res_sz = getline(&res_buf, &res_sz, file);

	if ((ssize_t)res_sz != -1) {
		if (res_buf[res_sz - 1] == '\n')
			res_buf[--res_sz] = '\0';
//TODO: trimming to res_sz?
	} else {
		free(res_buf); /* uclibc allocates a buffer even on EOF. WTF? */
		res_buf = NULL;
	}
	return res_buf;
}

#endif

#if 0
/* Faster routines (~twice as fast). +170 bytes. Unused as of 2008-07.
 *
 * NB: they stop at NUL byte too.
 * Performance is important here. Think "grep 50gigabyte_file"...
 * Ironically, grep can't use it because of NUL issue.
 * We sorely need C lib to provide fgets which reports size!
 *
 * Update:
 * Actually, uclibc and glibc have it. man getline. It's GNUism,
 *   but very useful one (if it's as fast as this code).
 * TODO:
 * - currently, sed and sort use bb_get_chunk_from_file and heavily
 *   depend on its "stop on \n or \0" behavior, and STILL they fail
 *   to handle all cases with embedded NULs correctly. So:
 * - audit sed and sort; convert them to getline FIRST.
 * - THEN ditch bb_get_chunk_from_file, replace it with getline.
 * - provide getline implementation for non-GNU systems.
 */

static char* xmalloc_fgets_internal(FILE *file, int *sizep)
{
	int len;
	int idx = 0;
	char *linebuf = NULL;

	while (1) {
		char *r;

		linebuf = xrealloc(linebuf, idx + 0x100);
		r = fgets(&linebuf[idx], 0x100, file);
		if (!r) {
			/* need to terminate in case this is error
			 * (EOF puts NUL itself) */
			linebuf[idx] = '\0';
			break;
		}
		/* stupid. fgets knows the len, it should report it somehow */
		len = strlen(&linebuf[idx]);
		idx += len;
		if (len != 0xff || linebuf[idx - 1] == '\n')
			break;
	}
	*sizep = idx;
	if (idx) {
		/* xrealloc(linebuf, idx + 1) is up to caller */
		return linebuf;
	}
	free(linebuf);
	return NULL;
}

/* Get line, remove trailing \n */
char* FAST_FUNC xmalloc_fgetline_fast(FILE *file)
{
	int sz;
	char *r = xmalloc_fgets_internal(file, &sz);
	if (r && r[sz - 1] == '\n')
		r[--sz] = '\0';
	return r; /* not xrealloc(r, sz + 1)! */
}

char* FAST_FUNC xmalloc_fgets(FILE *file)
{
	int sz;
	return xmalloc_fgets_internal(file, &sz);
}

/* Get line, remove trailing \n */
char* FAST_FUNC xmalloc_fgetline(FILE *file)
{
	int sz;
	char *r = xmalloc_fgets_internal(file, &sz);
	if (!r)
		return r;
	if (r[sz - 1] == '\n')
		r[--sz] = '\0';
	return xrealloc(r, sz + 1);
}
#endif
