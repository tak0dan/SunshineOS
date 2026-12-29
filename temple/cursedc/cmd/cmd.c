/* SPDX-License-Identifier: GPL-3.0-or-later
 * sunshine-temple-cmd: the command parser of Sunshine("...") from sunshine-tools-temple (HolyC), in CursedC (C subset).
 * Returns the command code; sun_cmd_arg gives the restore number. Behaviour copied from Sunshine() in Sunshine.HC. */
#define SUN_HELP 0
#define SUN_DOCTOR 1
#define SUN_BACKUP 2
#define SUN_BACKUP_LIST 3
#define SUN_RESTORE 4
#define SUN_UPDATE 5
#define SUN_UPDATE_RUN 6
#define SUN_UNDO 7

/* start of the argument: after the first word and the spaces that follow it */
int sun_arg_pos(const char *cmd)
{
    int i = 0;
    while (cmd[i] && cmd[i] != ' ')
        i++;
    while (cmd[i] == ' ')
        i++;
    return i;
}

/* the translator's libc subset has no strncmp: n bytes equal, stopping at the end of a */
int sun_prefix(const char *a, const char *b, int n)
{
    int i;
    for (i = 0; i < n; i++) {
        if (a[i] != b[i])
            return 0;
        if (!a[i])
            return 1;
    }
    return 1;
}

int sun_word_is(const char *cmd, const char *w)
{
    int i = 0;
    while (w[i]) {
        if (cmd[i] != w[i])
            return 0;
        i++;
    }
    return cmd[i] == 0 || cmd[i] == ' ';
}

int sun_cmd(const char *cmd)
{
    int a = sun_arg_pos(cmd);
    const char *arg = cmd + a;
    if (sun_word_is(cmd, "doctor"))
        return SUN_DOCTOR;
    if (sun_word_is(cmd, "backup")) {
        if (!arg[0])
            return SUN_BACKUP;
        if (!strcmp(arg, "list"))
            return SUN_BACKUP_LIST;
        if (sun_prefix(arg, "restore ", 8))
            return SUN_RESTORE;
        return SUN_HELP;
    }
    if (sun_word_is(cmd, "update")) {
        if (!strcmp(arg, "run"))
            return SUN_UPDATE_RUN;
        return SUN_UPDATE;
    }
    if (sun_word_is(cmd, "undo"))
        return SUN_UNDO;
    return SUN_HELP;
}

/* number after "restore ": spaces, optional '-', decimal digits (HolyC Str2I64 also reads 0x...; not copied) */
int sun_cmd_arg(const char *cmd)
{
    const char *p = cmd + sun_arg_pos(cmd) + 8;
    int n = 0, neg = 0;
    while (*p == ' ')
        p++;
    if (*p == '-') {
        neg = 1;
        p++;
    }
    while (*p >= '0' && *p <= '9') {
        n = n * 10 + (*p - '0');
        p++;
    }
    if (neg)
        return 0 - n;
    return n;
}
