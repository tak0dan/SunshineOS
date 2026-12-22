//Sunshine Temple package manager (paru-like).  Needs the network: SunNet;  first.
//  Spkg("install","name")  -S   Spkg("remove","name")  -R   Spkg("search","text")  -Ss
//  Spkg("update")          -Syu Spkg("list")           -Q   Spkg("sources")
//Repo (served over http):  <base>/index.TXT   name TAB version TAB sha256-of-PKG-file TAB description
//                          <base>/<name>-<version>.PKG      file TAB /path/under/C TAB size TAB sha256
//                          <base>/files/<name>-<version>/path/under/C
//Everything is downloaded and checked against the pinned hashes before the first file is written.
//The list of files and the backups of overwritten files are written before the first copy, so Spkg("remove")
//always undoes an install, even a half-done one.
#include "C:/Sun/Pkg/Sha256"

#define SPK_DIR "C:/Sun/Pkg"
U8 *spk_base=NULL;	//source that answered the last Spkg get

U8 *SpkField(U8 *s,I64 n)
{//nth tab-separated field of the line at s, MAlloced
  U8 *e,*r;
  while (n--) {
    while (*s && *s!='\t' && *s!='\n')
      s++;
    if (*s!='\t')
      return StrNew("");
    s++;
  }
  e=s;
  while (*e && *e!='\t' && *e!='\n' && *e!='\r')
    e++;
  r=MAlloc(e-s+1);
  MemCpy(r,s,e-s);
  r[e-s]=0;
  return r;
}

U8 *SpkNext(U8 *s)
{
  while (*s && *s!='\n')
    s++;
  if (*s)
    s++;
  return s;
}

U0 SpkMkDirs(U8 *path)
{//make every directory above the last / of path
  U8 *p=StrNew(path),*q=p+3;
  while (*q) {
    if (*q=='/') {
      *q=0;
      if (!FileFind(p,NULL,FUF_JUST_DIRS))
        DirMk(p);
      *q='/';
    }
    q++;
  }
  Free(p);
}

U8 *SpkRead(U8 *name,I64 *size)
{//whole file as text/bytes with a 0 appended, NULL when absent
  if (!FileFind(name,NULL,FUF_JUST_FILES))
    return NULL;
  return FileRead(name,size);
}

U0 SpkWriteText(U8 *name,U8 *text)
{
  SpkMkDirs(name);
  FileWrite(name,text,StrLen(text));
}

U8 *SpkSources()
{
  U8 *s=SpkRead(SPK_DIR "/Sources.TXT",NULL);
  if (!s) {
    SpkWriteText(SPK_DIR "/Sources.TXT","http://10.0.2.2:8000/repo\n");
    s=SpkRead(SPK_DIR "/Sources.TXT",NULL);
  }
  return s;
}

Bool SpkGet(U8 *rel,U8 **data,I64 *size)
{//try each source in order; spk_base remembers which one answered
  U8 *src=SpkSources(),*p=src,*base,*url;
  Bool ok=FALSE;
  while (*p && !ok) {
    base=SpkField(p,0);
    if (StrLen(base)) {
      url=MStrPrint("%s/%s",base,rel);
      if (!UrlGet(url,data,size)) {
        ok=TRUE;
        Free(spk_base);
        spk_base=StrNew(base);
      }
      Free(url);
    }
    Free(base);
    p=SpkNext(p);
  }
  Free(src);
  return ok;
}

U8 *SpkIndexLine(U8 *index,U8 *name)
{//pointer to the line of package name in index text, or NULL
  U8 *p=index,*f;
  Bool hit;
  while (*p) {
    f=SpkField(p,0);
    hit=!StrCmp(f,name);
    Free(f);
    if (hit)
      return p;
    p=SpkNext(p);
  }
  return NULL;
}

Bool SpkInstalled(U8 *name)
{
  U8 *f=MStrPrint(SPK_DIR "/Db/%s.TXT",name);
  Bool r=FileFind(f,NULL,FUF_JUST_FILES);
  Free(f);
  return r;
}

I64 SpkRemove(U8 *name)
{//delete the files of an installed package and put back what it had overwritten
  U8 *db=MStrPrint(SPK_DIR "/Db/%s.TXT",name),*t=SpkRead(db,NULL),*p,*kind,*a,*b;
  if (!t) {
    "SPKG-FAIL remove: %s is not installed\n",name;
    Free(db);
    return -1;
  }
  p=SpkNext(t);	//line 1 is the version
  while (*p) {
    kind=SpkField(p,0);a=SpkField(p,1);b=SpkField(p,2);
    if (!StrCmp(kind,"file")) {
      if (FileFind(a,NULL,FUF_JUST_FILES))
        Del(a);
    } else if (!StrCmp(kind,"backup")) {	//a=target, b=saved copy: back it goes
      I64 n;
      U8 *d=FileRead(b,&n);
      if (d) {
        FileWrite(a,d,n);
        Free(d);
        Del(b);
      }
    }
    Free(kind);Free(a);Free(b);
    p=SpkNext(p);
  }
  Del(db);
  "SPKG-OK removed %s\n",name;
  Free(t);Free(db);
  return 0;
}

I64 SpkInstall(U8 *name)
{
  U8 *index,*line,*ver,*want,*pkgrel,*pkg,*hex,*db,*dbt,*p,*path,*sz,*h,*rel,*url;
  U8 **datas;
  I64 *sizes,isz,psz,n=0,i,nb=0;
  Bool bad=FALSE;
  if (SpkInstalled(name)) {
    "SPKG-OK %s is already installed\n",name;
    return 0;
  }
  if (!SpkGet("index.TXT",&index,&isz)) {
    "SPKG-FAIL no source answered (is the network on? SunNet;)\n";
    return -1;
  }
  line=SpkIndexLine(index,name);
  if (!line) {
    "SPKG-FAIL no package %s\n",name;
    return -1;
  }
  ver=SpkField(line,1);want=SpkField(line,2);
  pkgrel=MStrPrint("%s-%s.PKG",name,ver);
  if (!SpkGet(pkgrel,&pkg,&psz)) {
    "SPKG-FAIL cannot fetch %s\n",pkgrel;
    return -1;
  }
  hex=MAlloc(65);
  Sha256Hex(pkg,psz,hex);
  if (StrICmp(hex,want)) {
    "SPKG-FAIL %s does not match the hash in the index\n",pkgrel;
    return -1;
  }
  for (p=pkg;*p;p=SpkNext(p))
    n++;
  datas=CAlloc(8*n);sizes=CAlloc(8*n);
  i=0;
  for (p=pkg;*p && !bad;p=SpkNext(p)) {	//download and check everything first
    path=SpkField(p,1);sz=SpkField(p,2);h=SpkField(p,3);
    if (*path!='/' || StrFind("..",path) || !StrNICmp(path,"/Sun/Pkg",8) || !StrNICmp(path,"/Temple",7))
      bad=TRUE;	//a package may not leave C: , climb out with .. or touch the manager's own state
    if (bad)
      "SPKG-FAIL refusing path %s\n",path;
    rel=MStrPrint("files/%s-%s%s",name,ver,path);
    if (!bad && !SpkGet(rel,&datas[i],&sizes[i])) {
      "SPKG-FAIL cannot fetch %s\n",rel;
      bad=TRUE;
    }
    if (!bad) {
      Sha256Hex(datas[i],sizes[i],hex);
      if (StrICmp(hex,h) || sizes[i]!=Str2I64(sz)) {
        "SPKG-FAIL %s does not match its pinned hash\n",path;
        bad=TRUE;
      }
    }
    Free(rel);Free(sz);Free(h);
    if (bad) {Free(path);break;}
    Free(path);
    i++;
  }
  if (bad)
    return -1;
  n=i;
  //record first: list of files and backups, then copy
  db=MStrPrint(SPK_DIR "/Db/%s.TXT",name);
  dbt=MStrPrint("%s\n",ver);
  i=0;
  for (p=pkg;i<n;p=SpkNext(p)) {
    path=SpkField(p,1);
    {U8 *fp=MStrPrint("C:%s",path);Free(path);path=fp;}
    U8 *t,*old;
    if (FileFind(path,NULL,FUF_JUST_FILES)) {
      nb++;
      old=MStrPrint(SPK_DIR "/Backup/%s/%d",name,nb);
      I64 on;
      U8 *od=FileRead(path,&on);
      SpkMkDirs(old);
      FileWrite(old,od,on);
      Free(od);
      t=MStrPrint("%sbackup\t%s\t%s\n",dbt,path,old);
      Free(old);
    } else
      t=MStrPrint("%sfile\t%s\n",dbt,path);
    Free(dbt);dbt=t;
    Free(path);
    i++;
  }
  SpkWriteText(db,dbt);
  i=0;
  for (p=pkg;i<n;p=SpkNext(p)) {
    path=SpkField(p,1);
    {U8 *fq=MStrPrint("C:%s",path);Free(path);path=fq;}
    SpkMkDirs(path);
    FileWrite(path,datas[i],sizes[i]);
    Free(path);
    i++;
  }
  "SPKG-OK installed %s %s (%d files)\n",name,ver,n;
  return 0;
}

U0 SpkSearch(U8 *text)
{
  U8 *index,*p,*n,*v,*d;
  I64 isz;
  if (!SpkGet("index.TXT",&index,&isz)) {
    "SPKG-FAIL no source answered (is the network on? SunNet;)\n";
    return;
  }
  for (p=index;*p;p=SpkNext(p)) {
    n=SpkField(p,0);v=SpkField(p,1);d=SpkField(p,3);
    if (!text || StrIMatch(text,n) || StrIMatch(text,d))
      "SPKG %s %s - %s\n",n,v,d;
    Free(n);Free(v);Free(d);
  }
}

U0 SpkList()
{
  CDirEntry *de=FilesFind(SPK_DIR "/Db/*.TXT"),*e;
  U8 *t,*name;
  I64 c=0;
  for (e=de;e;e=e->next) {
    t=SpkRead(e->full_name,NULL);
    name=StrNew(e->name);
    *StrLastOcc(name,".")=0;
    U8 *v=SpkField(t,0);
    "SPKG %s %s\n",name,v;
    c++;
    Free(v);Free(name);Free(t);
  }
  DirTreeDel(de);
  "SPKG-OK %d installed\n",c;
}

U0 SpkUpdate()
{//reinstall every installed package whose version in the index differs
  U8 *index,*t,*name,*cur,*line,*new;
  I64 isz,c=0;
  CDirEntry *de=FilesFind(SPK_DIR "/Db/*.TXT"),*e;
  if (!SpkGet("index.TXT",&index,&isz)) {
    "SPKG-FAIL no source answered (is the network on? SunNet;)\n";
    return;
  }
  for (e=de;e;e=e->next) {
    t=SpkRead(e->full_name,NULL);
    name=StrNew(e->name);*StrLastOcc(name,".")=0;
    cur=SpkField(t,0);
    line=SpkIndexLine(index,name);
    if (line) {
      new=SpkField(line,1);
      if (StrCmp(new,cur)) {
        "SPKG upgrading %s %s -> %s\n",name,cur,new;
        if (!SpkRemove(name) && !SpkInstall(name))
          c++;
      }
      Free(new);
    }
    Free(cur);Free(name);Free(t);
  }
  DirTreeDel(de);
  "SPKG-OK %d upgraded\n",c;
}

I64 Spkg(U8 *cmd,U8 *arg=NULL)
{
  if (!StrCmp(cmd,"install") || !StrCmp(cmd,"-S"))
    return SpkInstall(arg);
  if (!StrCmp(cmd,"remove") || !StrCmp(cmd,"-R"))
    return SpkRemove(arg);
  if (!StrCmp(cmd,"search") || !StrCmp(cmd,"-Ss"))
    SpkSearch(arg);
  else if (!StrCmp(cmd,"update") || !StrCmp(cmd,"-Syu"))
    SpkUpdate;
  else if (!StrCmp(cmd,"list") || !StrCmp(cmd,"-Q"))
    SpkList;
  else if (!StrCmp(cmd,"sources")) {
    U8 *s=SpkSources;
    "%s",s;
    Free(s);
  } else {
    "SPKG-FAIL unknown command %s\n",cmd;
    return -1;
  }
  return 0;
}
