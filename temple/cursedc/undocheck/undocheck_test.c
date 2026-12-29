/* fixtures for undocheck.c: prints the restore steps found in a sample Undo.HC, then sun_word cases */
int main(void)
{
    const char *undo = "//Undo\nTempleRestore(\"C:/Kernel.BIN.C\",\"C:/Temple/Bak/1\");\nDel(\"C:/Home/TOOM\");\n"
                       "TempleRestore(\"C:/Adam/AutoComplete.HC.Z\");\n  TempleRestore(\"indented\");\nTempleRestore(\"open\n"
                       "TempleRestore(\"\");\nTempleRestore(\"last\")";
    const char *w[5] = {"a \"b c\" d", "none", "\"open", "\"\"", "x\"y\"\"z\""};
    char name[64];
    int pos = 0, n = 0, i;
    while (1) {
        pos = sun_undo_next(undo, pos, name, 64);
        if (pos < 0)
            break;
        n++;
        printf("step %d [%s] next %d\n", n, name, pos);
    }
    for (i = 0; i < 5; i++) {
        int ok = sun_word(w[i], 0, strlen(w[i]), name, 64);
        printf("word %d [%s]\n", ok, name);
    }
    return 0;
}
