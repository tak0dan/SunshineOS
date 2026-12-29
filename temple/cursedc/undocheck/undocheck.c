/* SPDX-License-Identifier: GPL-3.0-or-later
 * sunshine-temple-undocheck: the Undo.HC scanner of SunDoctor (sunshine-tools-temple), in CursedC (C subset).
 * Every line that starts with TempleRestore( and holds a closed "quoted name" is one restore step. */

/* the line at text[pos] starts with TempleRestore( (the translator's libc subset has no strncmp) */
int sun_is_restore(const char *text, int pos)
{
    const char *k = "TempleRestore(";
    int i;
    for (i = 0; i < 14; i++)
        if (text[pos + i] != k[i])
            return 0;
    return 1;
}

/* first quoted string of text[from..to) into out; 1 if it is closed, 0 if there is none or it is open */
int sun_word(const char *text, int from, int to, char *out, int max)
{
    int p = from, i = 0;
    while (p < to && text[p] != '"')
        p++;
    if (p >= to)
        return 0;
    p++;
    while (p < to && text[p] != '"' && i < max - 1) {
        out[i] = text[p];
        i++;
        p++;
    }
    out[i] = 0;
    return p < to && text[p] == '"';
}

/* next restore step at or after pos: name into out, returns the position of the line after it; -1 when there is none */
int sun_undo_next(const char *text, int pos, char *out, int max)
{
    int e;
    while (text[pos]) {
        e = pos;
        while (text[e] && text[e] != '\n')
            e++;
        if (sun_is_restore(text, pos) && sun_word(text, pos, e, out, max)) {
            if (text[e])
                e++;
            return e;
        }
        if (text[e])
            e++;
        pos = e;
    }
    return -1;
}
