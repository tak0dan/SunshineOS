//Run in TempleOS:  #include "T:/SelfTest.HC";   (T: is whatever drive holds the CD)
//Uses C:/TempleTest only: a fake CD in C:/TempleTest/cd, a fake drive in C:/TempleTest/root.
#exe {Drv(*Fs->last_cc->lex_include_stk->full_name);};
#include "/Lib"
U8 *temple_lib=MStrPrint("%C:/Lib.HC",Drv2Let);

#define T_CD	"C:/TempleTest/cd"
#define T_ROOT	"C:/TempleTest/root"

U0 TFile(U8 *name,U8 *text)
{
  FileWrite(name,text,StrLen(text));
}

Bool TIs(U8 *name,U8 *text)
{
  I64 size=0;
  U8 *buf;
  Bool res;
  if (!FileFind(name))
    return FALSE;
  buf=FileRead(name,&size);
  res=size==StrLen(text) && !MemCmp(buf,text,size);
  Free(buf);
  return res;
}

U0 TFresh(U8 *list)
{
  DelTree("C:/TempleTest");
  TempleMkDirs(T_CD "/Payload/Home/A");
  TempleMkDirs(T_ROOT);
  TFile(T_CD "/Payload/Home/A/one.HC","one");
  TFile(T_CD "/Payload/Home/A/two.HC","two");
  TFile(T_CD "/Files.TXT",list);
  TempleCopy(temple_lib,T_CD "/Lib.HC");
}

U8 *t_results=StrNew("");

U0 TSay(Bool ok,U8 *name)
{//Kept and printed last, so one screen shows them all.
  if (ok)
    TempleAdd(&t_results,"TEMPLE-TEST PASS %s\n",name);
  else
    TempleAdd(&t_results,"TEMPLE-TEST FAIL %s\n",name);
}

U0 TempleSelfTest()
{
  Bool a,b;
  U8 *two="/Home/A/one.HC\n/Home/A/two.HC\n";

  TFresh(two);
  a=TempleConvert(T_CD,T_ROOT);
  a=a && TIs(T_ROOT "/Home/A/one.HC","one") && TIs(T_ROOT "/Home/A/two.HC","two");
  TempleUndo(T_ROOT);
  TSay(a && !FileFind(T_ROOT "/Home/A/one.HC") && !IsDir(T_ROOT "/Home"),"fresh");

  TFresh(two);
  TempleConvert(T_CD,T_ROOT);
  TFile(T_ROOT "/Home/A/one.HC","mine");
  a=TempleConvert(T_CD,T_ROOT);
  a=a && TIs(T_ROOT "/Home/A/one.HC","mine");
  TempleUndo(T_ROOT);
  TSay(a && !FileFind(T_ROOT "/Home/A/two.HC"),"rerun");

  TFresh(two);
  TempleMkDirs(T_ROOT "/Home/A");
  TFile(T_ROOT "/Home/A/one.HC","old");
  a=TempleConvert(T_CD,T_ROOT) && TIs(T_ROOT "/Home/A/one.HC","one");
  TempleUndo(T_ROOT);
  TSay(a && TIs(T_ROOT "/Home/A/one.HC","old") && !FileFind(T_ROOT "/Home/A/two.HC"),"existing_file_restored");

  TFresh("/Home/A/one.HC\n/Home/A/gone.HC\n");
  a=!TempleConvert(T_CD,T_ROOT) && !FileFind(T_ROOT "/Home/A/one.HC");
  TSay(a && !FileFind(T_ROOT "/Temple/Done"),"missing_source_changes_nothing");

  TFresh(two);	//as if the machine stopped before the end
  a=TempleConvert(T_CD,T_ROOT);
  TempleRm(T_ROOT "/Temple/Done");
  TempleRm(T_ROOT "/Home/A/two.HC");
  b=!TempleConvert(T_CD,T_ROOT) && !FileFind(T_ROOT "/Home/A/two.HC");
  TempleUndo(T_ROOT);
  TSay(a && b && !FileFind(T_ROOT "/Home/A/one.HC"),"half_done_must_be_undone");

  TFresh(two);
  TempleMkDirs(T_ROOT "/Home");
  TFile(T_ROOT "/Home/A","mine");
  a=!TempleConvert(T_CD,T_ROOT);
  TSay(a && TIs(T_ROOT "/Home/A","mine"),"file_in_the_way");

  TFresh(two);
  TempleConvert(T_CD,T_ROOT);
  TFile(T_ROOT "/Home/A/added.HC","mine");
  TempleUndo(T_ROOT);
  TSay(TIs(T_ROOT "/Home/A/added.HC","mine") && !FileFind(T_ROOT "/Home/A/one.HC"),"your_files_stay");

  DelTree("C:/TempleTest");
  "%s",t_results;
}

TempleSelfTest;
Cd("C:/Home");
