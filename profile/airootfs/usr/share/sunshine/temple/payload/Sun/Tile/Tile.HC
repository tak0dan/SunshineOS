//Sunshine tiling window manager: a subset of Hyprland's behaviour and config syntax.
//  TileStart; / TileStop;   config: C:/Sun/Tile/hyprland.conf  (bind = SUPER, Q, killactive ...)
//TempleOS hands a window manager only Ctrl-Alt-<letter> keys, so SUPER means Ctrl+Alt and every bind key is a letter.
//Windows are TempleOS tasks in the window ring.
#define TL_MAX 64
#define TL_WS  9
#define TL_BINDS 96

class CTlBind {
  I64 mods;     //SCF_CTRL|SCF_ALT (SUPER) and SCF_SHIFT as the bind asks
  I64 sc;       //upper-case letter of the key
  U8 disp[16];
  U8 arg[64];
};

CTask *tl_task=NULL;
CTask *tl_win[TL_MAX];
I64 tl_wsof[TL_MAX];
I64 tl_n=0,tl_ws=1,tl_nb=0,tl_gaps_in=0,tl_gaps_out=0,tl_gen=1,tl_laid=0;
CTlBind tl_bind[TL_BINDS];
I64 tl_hooked[26];
I64 tl_dbg=0,tl_dbg2=0,tl_dbg3=0,tl_dbg4=0,tl_trace=0;	//tl_trace=1; logs every key, bind and layout to C:/Sun/tl.log (this kernel has no serial port code)
U8 tl_var[16];
U8 *tl_logbuf=StrNew("");
I64 tl_logdirty=0;
#define TL_Q 16
I64 tl_q[TL_Q];		//binds pressed, as index+1; filled by the key callback, drained by the WM task
I64 tl_qh=0,tl_qt=0;

U0 TlLog(U8 *fmt,...)
{
  U8 *b,*n;
  if (!tl_trace)
    return;
  b=StrPrintJoin(NULL,fmt,argc,argv);
  n=MAlloc(StrLen(tl_logbuf)+StrLen(b)+1);
  StrCpy(n,tl_logbuf);
  StrCpy(n+StrLen(n),b);
  Free(tl_logbuf);
  tl_logbuf=n;
  Free(b);
  tl_logdirty=1;
}

U0 TlLogFlush()
{//disk access only from the WM task, never from the key callback
  if (tl_logdirty) {
    tl_logdirty=0;
    FileWrite("C:/Sun/tl.log",tl_logbuf,StrLen(tl_logbuf));
  }
}

I64 TlMod(U8 *name)
{
  if (!StrICmp(name,"SUPER") || !StrICmp(name,"MOD"))
    return SCF_CTRL|SCF_ALT;
  if (!StrICmp(name,"SHIFT"))
    return SCF_SHIFT;
  if (!StrICmp(name,"CTRL") || !StrICmp(name,"CONTROL"))
    return SCF_CTRL;
  return 0;
}

I64 TlKey(U8 *name)
{//the letter of a key name from the config, -1 when it is not a letter (TempleOS offers only Ctrl-Alt-letter)
  if (StrLen(name)==1 && ToUpper(*name)>='A' && ToUpper(*name)<='Z')
    return ToUpper(*name);
  return -1;
}

U0 TlSet(U8 *dst,U8 *src,I64 max)
{//copy at most max-1 characters
  I64 i;
  for (i=0;i<max-1 && src[i];i++)
    dst[i]=src[i];
  dst[i]=0;
}

U8 *TlTrim(U8 *s)
{
  U8 *e;
  while (*s==' ' || *s=='\t')
    s++;
  e=s+StrLen(s);
  while (e>s && (e[-1]==' ' || e[-1]=='\t' || e[-1]=='\r'))
    *--e=0;
  return s;
}

U0 TlParseLine(U8 *line)
{//one config line: "bind = MODS, lhs, dispatcher, arg", "gaps_in = N", "gaps_out = N", "variable = value"
  U8 *eq=StrFirstOcc(line,"="),*lhs,*rhs,*f[4],*p;
  I64 i,m;
  if (!eq || *line=='#')
    return;
  *eq=0;
  lhs=TlTrim(line);
  rhs=TlTrim(eq+1);
  if (!StrCmp(lhs,"gaps_in"))
    tl_gaps_in=Str2I64(rhs);
  else if (!StrCmp(lhs,"gaps_out"))
    tl_gaps_out=Str2I64(rhs);
  else if (*lhs=='$$')
    StrCpy(tl_var,rhs);
  else if (!StrCmp(lhs,"bind") && tl_nb<TL_BINDS) {
    for (i=0,p=rhs;i<4;i++) {	//split on the first three commas; missing fields are empty
      f[i]=p;
      if (i<3) {
        U8 *q=StrFirstOcc(p,",");
        if (q) {
          *q=0;
          p=q+1;
        } else
          p="";
      }
    }
    if (!*TlTrim(f[2]))
      return;
    m=0;
    U8 *mods=TlTrim(f[0]),*w;
    for (w=mods;*w;) {	//mods are space or + separated words
      U8 word[16];
      I64 k=0;
      while (*w && *w!=' ' && *w!='+' && k<15)
        word[k++]=*w++;
      word[k]=0;
      while (*w==' ' || *w=='+')
        w++;
      if (*word=='$$')	//a variable such as mod: only one is supported; the other words (SHIFT) still count
        m|=TlMod(tl_var);
      else
        m|=TlMod(word);
    }
    I64 sc=TlKey(TlTrim(f[1]));
    if (sc<0)
      return;
    tl_bind[tl_nb].mods=m;
    tl_bind[tl_nb].sc=sc;
    TlSet(tl_bind[tl_nb].disp,TlTrim(f[2]),16);
    TlSet(tl_bind[tl_nb].arg,TlTrim(f[3]),64);
    tl_nb++;
  }
}

U0 TlLoadConf(U8 *file)
{
  U8 *t=FileRead(file),*p=t,*e;
  tl_nb=0;tl_gaps_in=0;tl_gaps_out=0;
  StrPrint(tl_var,"SUPER");
  if (!t)
    return;
  while (*p) {
    e=p;
    while (*e && *e!='\n')
      e++;
    U8 *l=MAlloc(e-p+1);
    MemCpy(l,p,e-p);
    l[e-p]=0;
    TlParseLine(l);
    Free(l);
    p=e;
    if (*e)
      p++;
  }
  Free(t);
}

Bool TlIsWin(CTask *t)
{
  return TaskValidate(t) && t!=tl_task && t!=sys_winmgr_task && !Bt(&t->win_inhibit,WIf_SELF_FOCUS)
        && !Bt(&t->task_flags,TASKf_KILL_TASK) && t->parent_task!=NULL && t->win_right>=t->win_left;
}

I64 TlFind(CTask *t)
{
  I64 i;
  for (i=0;i<tl_n;i++)
    if (tl_win[i]==t)
      return i;
  return -1;
}

U0 TlSync()
{//forget closed windows, adopt new ones on the current workspace
  CTask *t=sys_winmgr_task;
  I64 i,j=0;
  for (i=0;i<tl_n;i++)
    if (TlIsWin(tl_win[i])) {
      tl_win[j]=tl_win[i];
      tl_wsof[j++]=tl_wsof[i];
    }
  if (j!=tl_n)
    tl_gen++;	//a window closed: tile the rest again
  tl_n=j;
  do {
    if (TlIsWin(t) && TlFind(t)<0 && tl_n<TL_MAX) {
      tl_win[tl_n]=t;
      tl_wsof[tl_n++]=tl_ws;
      tl_gen++;
    }
    t=t->next_task;
  } while (t!=sys_winmgr_task);
}

U0 TlPlace(CTask *t,I64 l,I64 top,I64 r,I64 b)
{
  WinHorz(l,r,t);
  WinVert(top,b,t);
}

CTask *TlFocused()
{
  CTask *t=sys_focus_task;
  if (TlFind(t)>=0)
    return t;
  return NULL;
}

U0 TlFixFocus()
{//after a workspace switch or a kill the focus must sit on a window that is shown
  I64 i;
  CTask *f=TlFocused;
  if (f && tl_wsof[TlFind(f)]==tl_ws)
    return;
  for (i=0;i<tl_n;i++)
    if (tl_wsof[i]==tl_ws) {
      WinToTop(tl_win[i]);
      return;
    }
}

U0 TlLayout()
{//dwindle: the first window takes half, the rest split the other half, turn by turn
  I64 i,l=tl_gaps_out,top=tl_gaps_out+1,r=TEXT_COLS-1-tl_gaps_out,b=TEXT_ROWS-1-tl_gaps_out,cnt=0,k=0,mid;
  if (tl_trace)
    TlLog("TILE layout ws=%d windows=%d\n",tl_ws,tl_n);
  for (i=0;i<tl_n;i++) {
    if (tl_wsof[i]==tl_ws) {
      LBts(&tl_win[i]->display_flags,DISPLAYf_SHOW);
      cnt++;
    } else {	//shortcut: TempleOS has no minimise, so a window on another workspace is parked as a small box in the corner
      LBtr(&tl_win[i]->display_flags,DISPLAYf_SHOW);
      TlPlace(tl_win[i],TEXT_COLS-5,TEXT_ROWS-3,TEXT_COLS-1,TEXT_ROWS-1);
    }
  }
  for (i=0;i<tl_n;i++) {
    if (tl_wsof[i]==tl_ws) {
    k++;
    if (k==cnt)
      TlPlace(tl_win[i],l,top,r,b);
    else if ((r-l)*1>=(b-top)*2) {	//a text cell is about twice as tall as wide in this font: split wide areas vertically
      mid=(l+r)/2;
      TlPlace(tl_win[i],l,top,mid-tl_gaps_in,b);
      l=mid+1+tl_gaps_in;
    } else {
      mid=(top+b)/2;
      TlPlace(tl_win[i],l,top,r,mid-tl_gaps_in);
      top=mid+1+tl_gaps_in;
    }
    }
  }
  if (tl_trace) {
    TlLog("LAYOUT ws=%d:",tl_ws);
    for (i=0;i<tl_n;i++)
      TlLog(" [w%d ws%d show%d %d,%d-%d,%d]",i,tl_wsof[i],Bt(&tl_win[i]->display_flags,DISPLAYf_SHOW),
            tl_win[i]->win_left,tl_win[i]->win_top,tl_win[i]->win_right,tl_win[i]->win_bottom);
    TlLog("\n");
  }
  WinZBufUpdate;	//clearing DISPLAYf_SHOW alone changes nothing on screen: the window manager only redraws after its z buffer is rebuilt
  TlFixFocus;
}

U0 TlSetWs(I64 n)
{
  if (n<1 || n>TL_WS)
    return;
  tl_ws=n;
  tl_gen++;
}

U0 TlOnWs(CTask **out,I64 *cnt)
{
  I64 i;
  *cnt=0;
  for (i=0;i<tl_n;i++)
    if (tl_wsof[i]==tl_ws)
      out[(*cnt)++]=tl_win[i];
}

U0 TlFocusStep(I64 d)
{
  CTask *w[TL_MAX],*f=TlFocused;
  I64 n,i,at=0;
  TlOnWs(w,&n);
  if (!n)
    return;
  for (i=0;i<n;i++)
    if (w[i]==f)
      at=i;
  WinToTop(w[(at+n+d)%n]);
}

U0 TlSwap(I64 d)
{//move the focused window one place in the tiling order
  CTask *f=TlFocused;
  I64 i=TlFind(f),j=i+d;
  while (j>=0 && j<tl_n && tl_wsof[j]!=tl_ws)
    j+=d;
  if (i<0 || j<0 || j>=tl_n)
    return;
  tl_win[i]=tl_win[j];tl_win[j]=f;
  tl_gen++;
}

I64 TlDir(U8 *arg)
{//l and u go back, r and d go forward
  if (*arg=='l' || *arg=='u')
    return -1;
  return 1;
}

U0 TlRun(U8 *cmd)
{//the body of an exec terminal: show and run the HolyC statement, then behave as a terminal
  "%s\n",cmd;
  ExePutS(cmd);
  Free(cmd);
  UserCmdLine;
}

U0 TlExec(U8 *arg)
{//exec: "term" or nothing opens a terminal; anything else is a HolyC statement run in a new terminal
  if (*arg && StrICmp(arg,"term"))
    Spawn(&TlRun,StrNew(arg),"Term");
  else
    Spawn(&UserCmdLine,,"Term");
}

U0 TlDispatch(U8 *disp,U8 *arg)
{
  CTask *f=TlFocused;
  I64 i;
  if (tl_trace)
    TlLog("TILE bind %s %s: ws=%d windows=%d focused=%d\n",disp,arg,tl_ws,tl_n,f!=NULL);
  if (!StrCmp(disp,"workspace"))
    TlSetWs(Str2I64(arg));
  else if (!StrCmp(disp,"movetoworkspace")) {
    if (f && (i=TlFind(f))>=0 && Str2I64(arg)>=1 && Str2I64(arg)<=TL_WS) {
      tl_wsof[i]=Str2I64(arg);
      tl_gen++;
    }
  } else if (!StrCmp(disp,"killactive")) {
    if (f)
      Kill(f,FALSE);
  } else if (!StrCmp(disp,"movefocus"))
    TlFocusStep(TlDir(arg));
  else if (!StrCmp(disp,"movewindow"))
    TlSwap(TlDir(arg));
  else if (!StrCmp(disp,"exec"))
    TlExec(arg);
}

U0 TlCB(I64 sc)
{//Ctrl-Alt-<letter> callback: run the matching bind
  I64 i,ch=ToUpper(ScanCode2Char(sc&0xFF));
  tl_dbg=sc;tl_dbg2=ch;
  TlLog("TILE key sc=%X ch=%d binds=%d\n",sc,ch,tl_nb);
  tl_dbg3=0;tl_dbg4=0;
  for (i=0;i<tl_nb;i++)
    if (tl_bind[i].sc==ch && (tl_bind[i].mods&SCF_SHIFT)==(sc&SCF_SHIFT)) {
      tl_dbg3=i+1;
      if ((tl_qh+1)%TL_Q!=tl_qt) {	//the callback only queues: killing or raising windows from the key handler is not safe
        tl_q[tl_qh]=i+1;
        tl_qh=(tl_qh+1)%TL_Q;
      }
      return;
    }
}

U0 TlDrain()
{//run the queued binds in the WM task
  I64 i;
  while (tl_qt!=tl_qh) {
    i=tl_q[tl_qt]-1;
    tl_qt=(tl_qt+1)%TL_Q;
    TlDispatch(tl_bind[i].disp,tl_bind[i].arg);
    tl_dbg4++;
  }
}

U0 TlTask(I64)
{
  I64 seen=-1;
  while (TRUE) {
    TlDrain;
    TlSync;
    if (seen!=tl_gen) {
      seen=tl_gen;
      TlLayout;
    }
    TlLogFlush;
    Sleep(50);
  }
}

U0 TileStop()
{
  I64 i;
  for (i=0;i<26;i++)
    if (tl_hooked[i]) {
      CtrlAltCBSet('A'+i,NULL);
      tl_hooked[i]=0;
    }
  if (tl_task) {
    Kill(tl_task);
    tl_task=NULL;
  }
  for (i=0;i<tl_n;i++)
    LBts(&tl_win[i]->display_flags,DISPLAYf_SHOW);
  WinZBufUpdate;
  tl_n=0;
}

U0 TileStart(U8 *conf="C:/Sun/Tile/hyprland.conf")
{
  I64 i;
  if (tl_task)
    TileStop;
  if (tl_trace) {
    Free(tl_logbuf);
    tl_logbuf=StrNew("");
  }
  TlLoadConf(conf);
  TlLog("TILE start binds=%d\n",tl_nb);
  MemSet(tl_hooked,0,sizeof(tl_hooked));	//globals are not zero when this file is compiled twice
  tl_n=0;tl_ws=1;tl_gen++;tl_qh=0;tl_qt=0;
  for (i=0;i<tl_nb;i++)
    if (!tl_hooked[tl_bind[i].sc-'A']) {
      CtrlAltCBSet(tl_bind[i].sc,&TlCB,"Tiling WM","Tiling WM");
      tl_hooked[tl_bind[i].sc-'A']=1;
    }
  tl_task=Spawn(&TlTask,NULL,"Tiling WM");
}
