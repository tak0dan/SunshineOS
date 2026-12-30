//translated by cursedc from C
#define SUN_HELP 0
#define SUN_DOCTOR 1
#define SUN_BACKUP 2
#define SUN_BACKUP_LIST 3
#define SUN_RESTORE 4
#define SUN_UPDATE 5
#define SUN_UPDATE_RUN 6
#define SUN_UNDO 7
I32 sun_arg_pos(U8 *cmd)
{
  I32 i = 0;
  while ((cmd[i] && (cmd[i] != ' ')))
    (i++);
  while ((cmd[i] == ' '))
    (i++);
  return i;
}
I32 sun_prefix(U8 *a, U8 *b, I32 n)
{
  I32 i;
  (i = 0);
  for (;(i < n);(i++))
  {
    if ((a[i] != b[i]))
      return 0;
    if ((!a[i]))
      return 1;
  }
  return 1;
}
I32 sun_word_is(U8 *cmd, U8 *w)
{
  I32 i = 0;
  while (w[i])
  {
    if ((cmd[i] != w[i]))
      return 0;
    (i++);
  }
  return ((cmd[i] == 0) || (cmd[i] == ' '));
}
I32 sun_cmd(U8 *cmd)
{
  I32 a = sun_arg_pos(cmd);
  U8 *arg = (cmd + a);
  if (sun_word_is(cmd, "doctor"))
    return SUN_DOCTOR;
  if (sun_word_is(cmd, "backup"))
  {
    if ((!arg[0]))
      return SUN_BACKUP;
    if ((!StrCmp(arg, "list")))
      return SUN_BACKUP_LIST;
    if (sun_prefix(arg, "restore ", 8))
      return SUN_RESTORE;
    return SUN_HELP;
  }
  if (sun_word_is(cmd, "update"))
  {
    if ((!StrCmp(arg, "run")))
      return SUN_UPDATE_RUN;
    return SUN_UPDATE;
  }
  if (sun_word_is(cmd, "undo"))
    return SUN_UNDO;
  return SUN_HELP;
}
I32 sun_cmd_arg(U8 *cmd)
{
  U8 *arg = (cmd + sun_arg_pos(cmd));
  U8 *p;
  I32 n = 0;
  I32 neg = 0;
  I32 d;
  if ((!sun_prefix(arg, "restore ", 8)))
    return 0;
  (p = (arg + 8));
  while (((*p) == ' '))
    (p++);
  if (((*p) == '-'))
  {
    (neg = 1);
    (p++);
  }
  while ((((*p) >= '0') && ((*p) <= '9')))
  {
    (d = ((*p) - '0'));
    if ((n > ((2147483647 - d) / 10)))
      (n = 2147483647);
    else
      (n = ((n * 10) + d));
    (p++);
  }
  if (neg)
    return (0 - n);
  return n;
}
I64 Main_cmd()
{
  U8 *t[14];
  t[0] = "doctor";
  t[1] = "doctor extra";
  t[2] = "backup";
  t[3] = "backup list";
  t[4] = "backup restore 12";
  t[5] = "backup restore   7";
  t[6] = "backup restore";
  t[7] = "backup nonsense";
  t[8] = "update";
  t[9] = "update run";
  t[10] = "update now";
  t[11] = "undo";
  t[12] = "help";
  t[13] = "";
  I32 i;
  (i = 0);
  for (;(i < 14);(i++))
    TPrint("[%s] %d %d\n",t[i],sun_cmd(t[i]),sun_cmd_arg(t[i]));
  return 0;
}
Main_cmd;
