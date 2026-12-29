/* SPDX-License-Identifier: GPL-3.0-or-later.
 * Host CLI: sunshine-temple-updiff-cursedc Files.TXT CDROOT TARGETROOT lists "new|changed PATH" like SunUpdate (CDROOT/Payload/PATH against TARGETROOT/PATH). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "updiff.c"
static char *slurp(const char *path, int *size)
{
    FILE *f = fopen(path, "rb");
    char *b;
    long n;
    *size = -1;
    if (!f)
        return NULL;
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    rewind(f);
    b = calloc(n + 1, 1);
    if (b && fread(b, 1, n, f) == (size_t)n)
        *size = (int)n;
    fclose(f);
    return b;
}
int main(int argc, char **argv)
{
    int sz, pos = 0, a, b, st, changed = 0, fresh = 0;
    char *list, line[1024], src[2048], dst[2048], *x, *y;
    if (argc != 4 || !(list = slurp(argv[1], &sz)) || sz < 0) {
        fprintf(stderr, "usage: sunshine-temple-updiff-cursedc Files.TXT CDROOT TARGETROOT\n");
        return 2;
    }
    while ((pos = sun_line_next(list, pos, line, sizeof line)) >= 0) {
        snprintf(src, sizeof src, "%s/Payload%s", argv[2], line);
        snprintf(dst, sizeof dst, "%s%s", argv[3], line);
        x = slurp(src, &a);
        y = slurp(dst, &b);
        st = sun_classify(a, b, x, y);
        if (st == 1) {
            fresh++;
            printf("new %s\n", line);
        } else if (st == 2) {
            changed++;
            printf("changed %s\n", line);
        }
        free(x);
        free(y);
    }
    free(list);
    return changed + fresh ? 1 : 0;
}
