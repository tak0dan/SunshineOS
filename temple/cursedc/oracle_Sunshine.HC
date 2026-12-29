//Sunshine tools for the Temple sun. Public domain, like TempleOS: use it, change it, no conditions.
//(The repository's LICENSE file says GPL-3.0-or-later for the Sunshine project; this HolyC file is also offered as public domain.)
//Load:  #include "C:/Sunshine/Sunshine";     then:  Sunshine("doctor");   or call  SunDoctor;
//Same command names as every other Sun. One address space, no daemons: each command is a function.
#define SUN_ROOT	"C:/Sunshine"
#define SUN_BAK		"C:/Sunshine/Backup"
I64 sun_bad=0;		//problems found by the running command

//--- the shared look: one sun glyph (CP437 15), green + for ok, red x for a problem, brown ! for a warning
U0 SunSec(U8 *s)
{
  "$$FG,14$$%c %s$$FG$$\n",15,s;
}
U0 SunOk(U8 *s)
{
  "$$FG,2$$+$$FG$$ %s\n",s;
}
U0 SunBad(U8 *s)
{
  "$$FG,4$$x$$FG$$ %s\n",s;
  sun_bad++;
}
U0 SunWarn(U8 *s)
{
  "$$FG,6$$!$$FG$$ %s\n",s;
}
U0 SunCheck(U8 *s,Bool good)
{
  if (good)
    SunOk(s);
  else
    SunBad(s);
}

//--- small file helpers (only the kernel calls TempleOS itself documents)
Bool SunIsFile(U8 *name)
{
  return FileFind(name,NULL,FUF_JUST_FILES);
}
Bool SunIsDir(U8 *name)
{
  return FileFind(name,NULL,FUF_JUST_DIRS);
}
I64 SunSize(U8 *name)
{//-1 when the file is missing.
  I64 n=-1;
  U8 *b;
  if (SunIsFile(name)) {
    b=FileRead(name,&n);
    Free(b);
  }
  return n;
}
Bool SunWriteCheck(U8 *name,U8 *buf,I64 size)
{//Write and read back. A full disk throws inside FileWrite.
  Bool res=FALSE;
  I64 n=0;
  U8 *b;
  try {
    FileWrite(name,buf,size);
    b=FileRead(name,&n);
    res=b && n==size && !MemCmp(b,buf,size);
    Free(b);
  } catch
    Fs->catch_except=TRUE;
  return res;
}
Bool SunCopyFile(U8 *src,U8 *dst)
{
  I64 n=0;
  U8 *b;
  Bool res=FALSE;
  if (SunIsFile(src) && (b=FileRead(src,&n))) {
    res=SunWriteCheck(dst,b,n);
    Free(b);
  }
  return res;
}
Bool SunMkDirs(U8 *path)
{//Every missing level. FALSE if a file is in the way.
  U8 *s=StrNew(path),*p=s;
  Bool ok=TRUE;
  I64 ch;
  while (ok) {
    ch=*p;
    if ((!ch || ch=='/') && p>s && p[-1]!=':') {
      *p=0;
      if (SunIsFile(s))
	ok=FALSE;
      else if (!SunIsDir(s))
	DirMk(s);
      *p=ch;
    }
    if (!ch)
      break;
    p++;
  }
  Free(s);
  return ok;
}
U8 *SunParent(U8 *path)
{
  U8 *s=StrNew(path),*p=s+StrLen(s);
  while (p>s && *p!='/')
    p--;
  *p=0;
  return s;
}
I64 SunCount(U8 *mask)
{//Entries matching mask (files and directories, not . and ..).
  I64 n=0;
  CDirEntry *list=FilesFind(mask,FUF_RECURSE|FUF_JUST_FILES),*de=list;
  while (de) {
    n++;
    de=de->next;
  }
  DirTreeDel(list);
  return n;
}
I64 SunNext(U8 *dir)
{//First number N for which dir/N does not exist.
  I64 n=1;
  U8 *p=MStrPrint("%s/%d",dir,n);
  while (SunIsDir(p)) {
    Free(p);
    n++;
    p=MStrPrint("%s/%d",dir,n);
  }
  Free(p);
  return n;
}
Bool SunWord(U8 *line,U8 *out,I64 max)
{//First quoted string of line into out. FALSE if there is none.
  U8 *p=StrFirstOcc(line,"\"");
  I64 i=0;
  if (!p)
    return FALSE;
  p++;
  while (*p && *p!='"' && i<max-1)
    out[i++]=*p++;
  out[i]=0;
  return *p=='"';
}

//--- sunshine-doctor: is the disk, the boot and the conversion in one piece?
I64 SunDoctor()
{//Returns the number of problems.
  U8 *undo=NULL,*text,*p,*q,name[160];
  I64 size=0,missing=0,steps=0;
  U8 probe[8]="sunshine";
  sun_bad=0;
  SunSec("Sunshine doctor - Temple");
  SunCheck("drive C is writable",DrvIsWritable('C'));
  SunCheck("a file written to C: reads back the same",SunWriteCheck("C:/Home/Sunshine.TMP",probe,8));
  Del("C:/Home/Sunshine.TMP",FALSE,FALSE,FALSE);
  SunCheck("boot kernel C:/0000Boot/0000Kernel.BIN.C is present",SunSize("C:/0000Boot/0000Kernel.BIN.C")>0);
  SunCheck("compiler image C:/Compiler/Compiler.BIN.Z is present",SunSize("C:/Compiler/Compiler.BIN.Z")>0);
  SunCheck("C:/Home and C:/Adam exist",SunIsDir("C:/Home") && SunIsDir("C:/Adam"));
  if (Let2Drv('D',FALSE))
    SunOk("spare drive D is present");
  else
    SunWarn("no drive D: no spare copy of the system");
  if (SunIsFile("C:/Temple/Done")) {
    SunOk("Temple conversion is complete (C:/Temple/Done)");
    SunCheck("the undo script exists",SunIsFile("C:/Temple/Undo.HC"));
    if (SunIsFile("C:/Temple/Undo.HC")) {	//every backup the undo needs must still be there
      text=FileRead("C:/Temple/Undo.HC");
      p=text;
      while (p && *p) {
	q=p;
	while (*p && *p!='\n')
	  p++;
	if (*p)
	  *p++=0;
	if (!StrNCmp(q,"TempleRestore(",14) && SunWord(q,name,160)) {
	  steps++;
	  if (!SunIsFile(name))
	    missing++;
	}
      }
      Free(text);
      if (missing)
	SunBad("a backup the undo needs is missing");
      else
	SunOk("every backup the undo needs is present");
    }
    if (SunIsDir("C:/Home/TOOM"))
      SunOk("TOOM is installed");
    else
      SunWarn("TOOM is not installed");
  } else if (SunIsFile("C:/Temple/Undo.HC"))
    SunBad("a conversion stopped half-way: #include \"C:/Temple/Undo.HC\"; undoes it");
  else
    SunWarn("this TempleOS has not been converted (Temple CD: #include \"T:/Convert.HC\";)");
  if (sun_bad)
    "%d problem(s)\n",sun_bad;
  else
    SunOk("all fine");
  return sun_bad;
}

//--- sunshine-backup: your files, copied; nothing is overwritten on restore
U0 SunBackup()
{
  I64 n=SunNext(SUN_BAK);
  U8 *dst=MStrPrint("%s/%d",SUN_BAK,n),*home;
  SunSec("Backing up C:/Home");
  if (!SunMkDirs(dst))
    SunBad("cannot make the backup folder");
  else {
    home=MStrPrint("%s/Home",dst);
    CopyTree("C:/Home",home);
    if (SunCount("C:/Home/*")==SunCount(home) && SunIsDir(home)) {
      SunOk("backup finished");
      "backup number %d (sunshine-backup list)\n",n;
    } else
      SunBad("the copy differs from the original");
    Free(home);
  }
  Free(dst);
}
U0 SunBackupList()
{
  I64 n=1;
  U8 *p=MStrPrint("%s/%d",SUN_BAK,n);
  SunSec("Backups");
  if (!SunIsDir(p))
    "  none yet\n";
  while (SunIsDir(p)) {
    "  %d\n",n;
    Free(p);
    n++;
    p=MStrPrint("%s/%d",SUN_BAK,n);
  }
  Free(p);
}
U0 SunRestore(I64 n)
{//Into C:/Home/Restored-N: nothing is overwritten.
  U8 *src=MStrPrint("%s/%d/Home",SUN_BAK,n),*dst=MStrPrint("C:/Home/Restored-%d",n);
  if (!SunIsDir(src))
    SunBad("no such backup");
  else if (SunIsDir(dst))
    SunBad("C:/Home/Restored-N already exists: nothing was overwritten");
  else {
    CopyTree(src,dst);
    SunOk("restored into the folder named above");
    "%s\n",dst;
  }
  Free(src);
  Free(dst);
}

//--- sunshine-update: components from a Temple CD whose files differ from the installed ones
//The CD (default T:) holds Files.TXT and Payload/ as built by the Temple converter.
I64 SunUpdate(U8 *cd="T:",Bool run=FALSE)
{//run=FALSE only lists. Changed files are backed up first, in C:/Sunshine/Backup/update-N.
  U8 *listf=MStrPrint("%s/Files.TXT",cd),*list,*p,*line,*src,*dst,*bak=NULL,*d;
  I64 changed=0,fresh=0,same=0,failed=0,n,a,b,state;
  U8 *x,*y;
  if (!SunIsFile(listf)) {
    SunBad("no Files.TXT on the Temple CD");
    Free(listf);
    return 0;
  }
  SunSec("Update");
  list=FileRead(listf);
  p=list;
  if (run) {
    n=SunNext(SUN_BAK);
    bak=MStrPrint("%s/%d",SUN_BAK,n);
    SunMkDirs(bak);
  }
  while (*p) {
    line=p;
    while (*p && *p!='\n')
      p++;
    if (*p)
      *p++=0;
    src=MStrPrint("%s/Payload%s",cd,line);
    dst=MStrPrint("C:%s",line);
    a=SunSize(src);
    b=SunSize(dst);
    state=0;			//0 same, 1 new, 2 changed
    if (b<0)
      state=1;
    else {
      x=FileRead(src,&a);
      y=FileRead(dst,&b);
      if (a!=b || MemCmp(x,y,a))
	state=2;
      Free(x);
      Free(y);
    }
    if (state==1) {
      fresh++;
      "  new      %s\n",line;
    } else if (state==2) {
      changed++;
      "  changed  %s\n",line;
    } else
      same++;
    if (run && state) {
      if (state==2) {
	d=MStrPrint("%s/Files%s",bak,line);
	x=SunParent(d);
	SunMkDirs(x);
	if (!SunCopyFile(dst,d))
	  failed++;
	Free(x);
	Free(d);
      }
      x=SunParent(dst);
      SunMkDirs(x);
      Free(x);
      if (!SunCopyFile(src,dst))
	failed++;
    }
    Free(src);
    Free(dst);
  }
  Free(list);
  Free(listf);
  if (failed)
    SunBad("some files could not be copied; the originals are in the backup folder");
  else if (!changed && !fresh)
    SunOk("already up to date");
  else if (run)
    SunOk("updated; the previous files are in the backup folder");
  else
    "%d changed, %d new, %d the same. Run: Sunshine(\"update run\");\n",changed,fresh,same;
  Free(bak);
  return changed+fresh;
}

//--- the shell wrapper: Sunshine("doctor");  Sunshine("backup list");  Sunshine("undo");
U0 SunHelp()
{
  "Sunshine commands (Temple):\n"
  "  doctor                disk, boot and conversion checks\n"
  "  backup [list|restore N]   copy C:/Home; restore into C:/Home/Restored-N\n"
  "  update [run]          compare the Temple CD (T:) with what is installed\n"
  "  undo                  undo the Temple conversion (C:/Temple/Undo.HC)\n"
  "  help\n";
}
U0 Sunshine(U8 *cmd="help")
{
  U8 *c=StrNew(cmd),*arg=c;
  while (*arg && *arg!=' ')
    arg++;
  if (*arg)
    *arg++=0;
  while (*arg==' ')
    arg++;
  if (!StrCmp(c,"doctor"))
    SunDoctor;
  else if (!StrCmp(c,"backup")) {
    if (!*arg)
      SunBackup;
    else if (!StrCmp(arg,"list"))
      SunBackupList;
    else if (!StrNCmp(arg,"restore ",8))
      SunRestore(Str2I64(arg+8));
    else
      SunHelp;
  } else if (!StrCmp(c,"update"))
    SunUpdate("T:",!StrCmp(arg,"run"));
  else if (!StrCmp(c,"undo")) {
    if (SunIsFile("C:/Temple/Undo.HC"))
      ExeFile("C:/Temple/Undo.HC");
    else
      SunWarn("nothing to undo");
  } else
    SunHelp;
  Free(c);
}
