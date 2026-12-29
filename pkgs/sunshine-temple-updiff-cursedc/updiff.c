/* SPDX-License-Identifier: GPL-3.0-or-later
 * sunshine-temple-updiff: the file-list and compare logic of SunUpdate and the path helpers of SunMkDirs/SunParent
 * (sunshine-tools-temple), in CursedC (C subset). */

/* next line of list from pos into out (cut at max-1), returns the position after it; -1 at the end. An empty line is a line. */
int sun_line_next(const char *list, int pos, char *out, int max)
{
    int i = 0;
    if (!list[pos])
        return -1;
    while (list[pos] && list[pos] != '\n') {
        if (i < max - 1) {
            out[i] = list[pos];
            i++;
        }
        pos++;
    }
    out[i] = 0;
    if (list[pos])
        pos++;
    return pos;
}

/* 0 same, 1 new (destination missing: dstsize < 0), 2 changed (size or bytes differ) */
int sun_classify(int srcsize, int dstsize, const char *src, const char *dst)
{
    int i;
    if (dstsize < 0)
        return 1;
    if (srcsize != dstsize)
        return 2;
    for (i = 0; i < srcsize; i++)
        if (src[i] != dst[i])
            return 2;
    return 0;
}

/* path without its last component ("" when there is no '/') */
void sun_parent(const char *path, char *out)
{
    int n = strlen(path), i;
    while (n > 0 && path[n] != '/')
        n--;
    for (i = 0; i < n; i++)
        out[i] = path[i];
    out[n] = 0;
}

/* the folders SunMkDirs creates, shortest first: next prefix of path at or after pos into out, returns the position to resume at; -1 when done.
 * A ':' before the separator (drive "C:/") is not a folder. */
int sun_dir_next(const char *path, int pos, char *out)
{
    int len = strlen(path), p = pos, i;
    while (p <= len) {
        if ((p == len || path[p] == '/') && p > 0 && path[p - 1] != ':') {
            for (i = 0; i < p; i++)
                out[i] = path[i];
            out[p] = 0;
            return p + 1;
        }
        p++;
    }
    return -1;
}
