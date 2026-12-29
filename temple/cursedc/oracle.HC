//Reference run: the ORIGINAL SunWord and SunParent from sunshine-tools-temple on the same inputs the CursedC tests use.
//Output lines are the same as the translated tests print, so the host can compare them.
U0 OracleMain()
{
  U8 *w[5],*p[5];
  w[0]="a \"b c\" d"; w[1]="none"; w[2]="\"open"; w[3]="\"\""; w[4]="x\"y\"\"z\"";
  p[0]="C:/Sun/Backup/3/Files/Sun/A.HC"; p[1]="C:/A.HC"; p[2]="noslash"; p[3]="C:/"; p[4]="/x";
  U8 name[64],*d;
  I64 i,ok;
  for (i=0;i<5;i++) {
    ok=SunWord(w[i],name,64);
    TPrint("word %d [%s]\n",ok,name);
  }
  for (i=0;i<5;i++) {
    d=SunParent(p[i]);
    TPrint("parent [%s] -> [%s]\n",p[i],d);
    Free(d);
  }
}
OracleMain;
