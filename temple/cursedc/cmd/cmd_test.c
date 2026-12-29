/* fixtures for cmd.c: prints "<command> -> code arg" */
int main(void)
{
    const char *t[14] = {"doctor", "doctor extra", "backup", "backup list", "backup restore 12", "backup restore   7",
                         "backup restore", "backup nonsense", "update", "update run", "update now", "undo", "help", ""};
    int i;
    for (i = 0; i < 14; i++)
        printf("[%s] %d %d\n", t[i], sun_cmd(t[i]), sun_cmd_arg(t[i]));
    return 0;
}
