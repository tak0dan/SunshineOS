//translated by cursedc from C
I32 sun_is_restore(U8 *text, I32 pos)
{
  U8 *k = "TempleRestore(";
  I32 i;
  (i = 0);
  for (;(i < 14);(i++))
    if ((text[(pos + i)] != k[i]))
      return 0;
  return 1;
}
I32 sun_word(U8 *text, I32 from, I32 to, U8 *out, I32 max)
{
  I32 p = from;
  I32 i = 0;
  while (((p < to) && (text[p] != '"')))
    (p++);
  if ((p >= to))
    return 0;
  (p++);
  while ((((p < to) && (text[p] != '"')) && (i < (max - 1))))
  {
    (out[i] = text[p]);
    (i++);
    (p++);
  }
  (out[i] = 0);
  return ((p < to) && (text[p] == '"'));
}
I32 sun_undo_next(U8 *text, I32 pos, U8 *out, I32 max)
{
  I32 e;
  while (text[pos])
  {
    (e = pos);
    while ((text[e] && (text[e] != '\n')))
      (e++);
    if ((sun_is_restore(text, pos) && sun_word(text, pos, e, out, max)))
    {
      if (text[e])
        (e++);
      return e;
    }
    if (text[e])
      (e++);
    (pos = e);
  }
  return (-1);
}
I64 Main_undocheck()
{
  I32 ok;
  U8 *undo = "//Undo\nTempleRestore(\"C:/Kernel.BIN.C\",\"C:/Temple/Bak/1\");\nDel(\"C:/Home/TOOM\");\nTempleRestore(\"C:/Adam/AutoComplete.HC.Z\");\n  TempleRestore(\"indented\");\nTempleRestore(\"open\nTempleRestore(\"\");\nTempleRestore(\"last\")";
  U8 *w[5];
  w[0] = "a \"b c\" d";
  w[1] = "none";
  w[2] = "\"open";
  w[3] = "\"\"";
  w[4] = "x\"y\"\"z\"";
  U8 name[64];
  I32 pos = 0;
  I32 n = 0;
  I32 i;
  while (1)
  {
    (pos = sun_undo_next(undo, pos, name, 64));
    if ((pos < 0))
      break;
    (n++);
    TPrint("step %d [%s] next %d\n",n,name,pos);
  }
  (i = 0);
  for (;(i < 5);(i++))
  {
    ok = sun_word(w[i], 0, StrLen(w[i]), name, 64);
    TPrint("word %d [%s]\n",ok,name);
  }
  return 0;
}
Main_undocheck;
