//Temple conversion library. TempleConvert lists every change in
//<root>/Temple/Undo.HC before it makes the first one.
I64 temple_failures=0;	//undo steps that did not work

Bool TempleIsFile(U8 *name)
{
  return FileFind(name,NULL,FUF_JUST_FILES);
}

Bool TempleIsDir(U8 *name)
{
  return FileFind(name,NULL,FUF_JUST_DIRS);
}

U0 TempleAdd(U8 **_s,U8 *fmt,U8 *a,U8 *b=NULL)
{//Append one formatted line to a MAlloced string.
  U8 *line=MStrPrint(fmt,a,b),*s=MStrPrint("%s%s",*_s,line);
  Free(line);
  Free(*_s);
  *_s=s;
}

U8 *TempleParent(U8 *path)
{
  U8 *s=StrNew(path),*p=s+StrLen(s);
  while (p>s && *p!='/')
    p--;
  *p=0;
  return s;
}

Bool TempleMkDirs(U8 *path)
{//Make every missing level. FALSE if a file is in the way (DirMk would clobber it).
  U8 *s=StrNew(path),*p=s;
  Bool ok=TRUE;
  I64 ch;
  while (ok) {
    ch=*p;
    if ((!ch || ch=='/') && p>s && p[-1]!=':') {
      *p=0;
      if (TempleIsFile(s))
	ok=FALSE;
      else if (!TempleIsDir(s))
	DirMk(s);
      *p=ch;
    }
    if (!ch)
      break;
    p++;
  }
  ok=ok && TempleIsDir(s);
  Free(s);
  return ok;
}

Bool TempleHolds(U8 *name,U8 *buf,I64 size)
{//Does file name hold exactly these bytes?
  I64 n=0;
  U8 *b;
  Bool res=FALSE;
  if (TempleIsFile(name)) {
    b=FileRead(name,&n);
    res=b && n==size && !MemCmp(b,buf,size);
    Free(b);
  }
  return res;
}

Bool TempleWrite(U8 *name,U8 *buf,I64 size)
{//Write and read back. A full disk throws inside FileWrite.
  Bool res=FALSE;
  try {
    FileWrite(name,buf,size);
    res=TempleHolds(name,buf,size);
  } catch
    Fs->catch_except=TRUE;
  return res;
}

Bool TempleCopy(U8 *src,U8 *dst)
{
  I64 n=0;
  U8 *buf;
  Bool res=FALSE;
  if (TempleIsFile(src) && (buf=FileRead(src,&n))) {
    res=TempleWrite(dst,buf,n);
    Free(buf);
  }
  return res;
}

//Steps used by Undo.HC. Running them again is harmless.
U0 TempleRm(U8 *name)
{
  if (TempleIsFile(name))
    Del(name,FALSE,FALSE,FALSE);
  if (TempleIsFile(name))
    temple_failures++;
}

U0 TempleRmDir(U8 *name)
{//Only if empty: what you added to it stays.
  U8 *mask;
  CDirEntry *list,*de;
  Bool empty=TRUE;
  if (TempleIsDir(name)) {
    mask=MStrPrint("%s/*",name);
    list=de=FilesFind(mask);
    while (de) {
      if (StrCmp(de->name,".") && StrCmp(de->name,".."))
	empty=FALSE;
      de=de->next;
    }
    DirTreeDel(list);
    Free(mask);
    if (empty)
      DelTree(name);
  }
}

U0 TempleRestore(U8 *backup,U8 *name)
{
  if (!TempleCopy(backup,name)) {
    "Temple: could not restore %s from %s\n",name,backup;
    temple_failures++;
  }
}

U0 TempleUndoEnd(U8 *root)
{
  U8 *state=MStrPrint("%s/Temple",root);
  if (temple_failures)
    "Temple: undo incomplete (%d). Backups stay in %s/Backup\n",temple_failures,state;
  else {
    DelTree(state);
    "Temple: undone.\n";
  }
  temple_failures=0;
  Free(state);
}

U0 TempleUndo(U8 *root="C:")
{//Also works after a reboot as: #include "C:/Temple/Undo";
  U8 *undo=MStrPrint("%s/Temple/Undo.HC",root),
     *done=MStrPrint("%s/Temple/Done",root);
  if (TempleIsFile(undo)) {
    TempleRm(done);
    ExeFile(undo);
  } else
    "Temple: nothing to undo.\n";
  Free(undo);
  Free(done);
}

Bool TemplePlan(U8 *cd,U8 *root,U8 *list)
{//Check the sources, back up what will be overwritten and write Undo.HC.
  U8 *line,*p=list,*src,*dst,*bak,*dir,*up,
     *rm=StrNew(""),*dirs=StrNew(""),*restore=StrNew(""),*script;
  Bool ok=TRUE;
  while (ok && *p) {
    line=p;
    while (*p && *p!='\n')
      p++;
    if (*p)
      *p++=0;
    src=MStrPrint("%s/Payload%s",cd,line);
    dst=MStrPrint("%s%s",root,line);
    bak=MStrPrint("%s/Temple/Backup%s",root,line);
    if (!TempleIsFile(src)) {
      "Temple: missing on the CD: %s\n",src;
      ok=FALSE;
    } else if (TempleIsDir(dst)) {
      "Temple: a directory is in the way: %s\n",dst;
      ok=FALSE;
    } else {
      dir=TempleParent(dst);
      if (TempleIsFile(dst)) {
	up=TempleParent(bak);
	ok=TempleMkDirs(up) && TempleCopy(dst,bak);
	Free(up);
	if (ok)
	  TempleAdd(&restore,"TempleRestore(\"%s\",\"%s\");\n",bak,dst);
	else
	  "Temple: cannot back up %s\n",dst;
      } else
	TempleAdd(&rm,"TempleRm(\"%s\");\n",dst);
      //Deepest first; repeats are harmless.
      while (ok && StrLen(dir)>StrLen(root)) {
	if (TempleIsFile(dir)) {
	  "Temple: a file is in the way: %s\n",dir;
	  ok=FALSE;
	} else if (!TempleIsDir(dir))
	  TempleAdd(&dirs,"TempleRmDir(\"%s\");\n",dir);
	up=TempleParent(dir);
	Free(dir);
	dir=up;
      }
      Free(dir);
    }
    Free(src);
    Free(dst);
    Free(bak);
  }
  if (ok) {
    script=MStrPrint("#include \"%s/Temple/Lib.HC\";\n%s%s%sTempleUndoEnd(\"%s\");\n",
		     root,rm,dirs,restore,root);
    dst=MStrPrint("%s/Temple/Undo.HC",root);
    ok=TempleWrite(dst,script,StrLen(script));
    if (!ok) {
      "Temple: cannot write %s\n",dst;
      TempleRm(dst);
    }
    Free(dst);
    Free(script);
  }
  Free(rm);
  Free(dirs);
  Free(restore);
  return ok;
}

Bool TempleInstall(U8 *cd,U8 *root,U8 *list,U8 **_log)
{//Copy the files. Stops at the first failure.
  U8 *line,*p=list,*src,*dst,*dir;
  Bool ok=TRUE;
  while (ok && *p) {
    line=p;
    while (*p && *p!='\n')
      p++;
    if (*p)
      *p++=0;
    src=MStrPrint("%s/Payload%s",cd,line);
    dst=MStrPrint("%s%s",root,line);
    dir=TempleParent(dst);
    ok=TempleMkDirs(dir) && TempleCopy(src,dst);
    if (ok)
      TempleAdd(_log,"copied %s\n",dst);
    else {
      "Temple: copy failed: %s\n",dst;
      TempleAdd(_log,"FAILED %s\n",dst);
    }
    Free(src);
    Free(dst);
    Free(dir);
  }
  return ok;
}

Bool TempleConvert(U8 *cd_dir,U8 *root)
{//Install the CD at cd_dir onto root ("C:"). No trailing slash on root.
  U8 *cd=StrNew(cd_dir),*state=MStrPrint("%s/Temple",root),
     *done=MStrPrint("%s/Done",state),*undo=MStrPrint("%s/Undo.HC",state),
     *lib=MStrPrint("%s/Lib.HC",state),*logf=MStrPrint("%s/Log.DD",state),
     *bakd=MStrPrint("%s/Backup",state),*listf,*cdlib,*list,*copy,*log;
  Bool ok=FALSE;
  if (cd[StrLen(cd)-1]=='/')
    cd[StrLen(cd)-1]=0;
  listf=MStrPrint("%s/Files.TXT",cd);
  cdlib=MStrPrint("%s/Lib.HC",cd);
  if (TempleIsFile(done)) {
    "Temple: already converted, nothing changed.\n";
    ok=TRUE;
  } else if (TempleIsFile(undo))
    "Temple: a conversion stopped half-way. Undo it first: #include \"%s\";\n",undo;
  else if (!TempleIsFile(listf))
    "Temple: no %s\n",listf;
  else if (!TempleMkDirs(bakd) || !TempleCopy(cdlib,lib))
    "Temple: cannot write to %s\n",state;
  else {
    list=FileRead(listf);
    copy=StrNew(list);	//both passes cut their list into lines
    log=StrNew("");
    if (TemplePlan(cd,root,list)) {
      ok=TempleInstall(cd,root,copy,&log) && TempleWrite(done,"ok\n",3);
      TempleWrite(logf,log,StrLen(log));
      if (ok)
	"Temple: converted. Undo: #include \"%s\";\n",undo;
      else
	"Temple: stopped. Undo: #include \"%s\";\n",undo;
    } else
      "Temple: nothing changed.\n";
    Free(list);
    Free(copy);
    Free(log);
  }
  Free(cd);
  Free(state);
  Free(done);
  Free(undo);
  Free(lib);
  Free(logf);
  Free(bakd);
  Free(listf);
  Free(cdlib);
  return ok;
}
