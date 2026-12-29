/* SPDX-License-Identifier: GPL-3.0-or-later. Host CLI: sunshine-temple-cmd-cursedc "backup restore 3" prints "<code> <number>" (codes in cmd.c). */
#include <stdio.h>
#include <string.h>
#include "cmd.c"
int main(int argc, char **argv)
{
    char buf[256] = "";
    int i;
    for (i = 1; i < argc; i++) {
        if (strlen(buf) + strlen(argv[i]) + 2 >= sizeof buf)
            return 2;
        if (i > 1)
            strcat(buf, " ");
        strcat(buf, argv[i]);
    }
    printf("%d %d\n", sun_cmd(buf), sun_cmd_arg(buf));
    return 0;
}
