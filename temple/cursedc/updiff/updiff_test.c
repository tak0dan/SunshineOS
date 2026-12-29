/* fixtures for updiff.c */
int main(void)
{
    const char *list = "/Sun/A.HC\n/Sun/B.HC\n\n/Home/C.HC";
    const char *p[5] = {"C:/Sun/Backup/3/Files/Sun/A.HC", "C:/A.HC", "noslash", "C:/", "/x"};
    char line[32], d[64];
    int pos = 0, n = 0, i;
    while (1) {
        pos = sun_line_next(list, pos, line, 32);
        if (pos < 0)
            break;
        n++;
        printf("line %d [%s] next %d\n", n, line, pos);
    }
    pos = sun_line_next("long-line-here\n", 0, line, 5);
    printf("cut [%s] %d\n", line, pos);
    printf("class %d %d %d %d\n", sun_classify(3, -1, "abc", ""), sun_classify(3, 3, "abc", "abc"),
           sun_classify(3, 3, "abc", "abd"), sun_classify(3, 4, "abc", "abcd"));
    for (i = 0; i < 5; i++) {
        sun_parent(p[i], d);
        printf("parent [%s] -> [%s]\n", p[i], d);
    }
    pos = 0;
    while (1) {
        pos = sun_dir_next("C:/Sunshine/Backup/4/Home", pos, d);
        if (pos < 0)
            break;
        printf("mkdir [%s] %d\n", d, pos);
    }
    return 0;
}
