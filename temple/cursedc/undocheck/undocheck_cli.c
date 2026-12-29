/* SPDX-License-Identifier: GPL-3.0-or-later. Host CLI: sunshine-temple-undocheck-cursedc Undo.HC prints one restore target per line. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "undocheck.c"
int main(int argc, char **argv)
{
    FILE *f;
    char *text, name[256];
    long n;
    int pos = 0;
    if (argc != 2 || !(f = fopen(argv[1], "rb"))) {
        fprintf(stderr, "usage: sunshine-temple-undocheck-cursedc Undo.HC\n");
        return 2;
    }
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    rewind(f);
    text = calloc(n + 1, 1);
    if (!text || fread(text, 1, n, f) != (size_t)n)
        return 2;
    fclose(f);
    while ((pos = sun_undo_next(text, pos, name, sizeof name)) >= 0)
        printf("%s\n", name);
    free(text);
    return 0;
}
