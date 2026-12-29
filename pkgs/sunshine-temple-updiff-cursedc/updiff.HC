//translated by cursedc from C
I32 sun_line_next(U8 *list, I32 pos, U8 *out, I32 max)
{
  I32 i = 0;
  if ((!list[pos]))
    return (-1);
  while ((list[pos] && (list[pos] != '\n')))
  {
    if ((i < (max - 1)))
    {
      (out[i] = list[pos]);
      (i++);
    }
    (pos++);
  }
  (out[i] = 0);
  if (list[pos])
    (pos++);
  return pos;
}
I32 sun_classify(I32 srcsize, I32 dstsize, U8 *src, U8 *dst)
{
  I32 i;
  if ((dstsize < 0))
    return 1;
  if ((srcsize != dstsize))
    return 2;
  (i = 0);
  for (;(i < srcsize);(i++))
    if ((src[i] != dst[i]))
      return 2;
  return 0;
}
U0 sun_parent(U8 *path, U8 *out)
{
  I32 n = StrLen(path);
  I32 i;
  while (((n > 0) && (path[n] != '/')))
    (n--);
  (i = 0);
  for (;(i < n);(i++))
    (out[i] = path[i]);
  (out[n] = 0);
}
I32 sun_dir_next(U8 *path, I32 pos, U8 *out)
{
  I32 len = StrLen(path);
  I32 p = pos;
  I32 i;
  while ((p <= len))
  {
    if (((((p == len) || (path[p] == '/')) && (p > 0)) && (path[(p - 1)] != ':')))
    {
      (i = 0);
      for (;(i < p);(i++))
        (out[i] = path[i]);
      (out[p] = 0);
      return (p + 1);
    }
    (p++);
  }
  return (-1);
}
I64 Main_updiff()
{
  U8 *list = "/Sun/A.HC\n/Sun/B.HC\n\n/Home/C.HC";
  U8 *p[5];
  p[0] = "C:/Sun/Backup/3/Files/Sun/A.HC";
  p[1] = "C:/A.HC";
  p[2] = "noslash";
  p[3] = "C:/";
  p[4] = "/x";
  U8 line[32];
  U8 d[64];
  I32 pos = 0;
  I32 n = 0;
  I32 i;
  while (1)
  {
    (pos = sun_line_next(list, pos, line, 32));
    if ((pos < 0))
      break;
    (n++);
    TPrint("line %d [%s] next %d\n",n,line,pos);
  }
  (pos = sun_line_next("long-line-here\n", 0, line, 5));
  TPrint("cut [%s] %d\n",line,pos);
  TPrint("class %d %d %d %d\n",sun_classify(3, (-1), "abc", ""),sun_classify(3, 3, "abc", "abc"),sun_classify(3, 3, "abc", "abd"),sun_classify(3, 4, "abc", "abcd"));
  (i = 0);
  for (;(i < 5);(i++))
  {
    sun_parent(p[i], d);
    TPrint("parent [%s] -> [%s]\n",p[i],d);
  }
  (pos = 0);
  while (1)
  {
    (pos = sun_dir_next("C:/Sunshine/Backup/4/Home", pos, d));
    if ((pos < 0))
      break;
    TPrint("mkdir [%s] %d\n",d,pos);
  }
  return 0;
}
Main_updiff;
