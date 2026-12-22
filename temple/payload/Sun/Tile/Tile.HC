//Sunshine tiling window manager: a subset of Hyprland's behaviour and config syntax.
//  TileStart; / TileStop;   config: C:/Sun/Tile/hyprland.conf  (bind = SUPER, Q, killactive ...)
//SUPER is the Alt key here (TempleOS keeps Ctrl-Alt for itself).  Windows are TempleOS tasks in the window ring.
#define TL_MAX 64
#define TL_WS  9
#define TL_BINDS 96

class CTlBind {
  I64 mods;     //SCF_ALT|SCF_SHIFT|SCF_CTRL bits that must be down
  I64 sc;       //scan code (low byte) of the key
  U8 disp[16];
  U8 arg[64];
};

CTask *tl_task=NULL;
CTask *tl_win[TL_MAX];
I64 tl_wsof[TL_MAX];
I64 tl_n=0,tl_ws=1,tl_nb=0,tl_gaps_in=0,tl_gaps_out=0,tl_gen=1,tl_laid=0;
CTlBind tl_bind[TL_BINDS];
CKeyDevEntry *tl_kd=NULL;
U8 tl_var[16];

I64 TlMod(U8 *name)
{
  if (!StrICmp(name,"SUPER") || !StrICmp(name,"ALT") || !StrICmp(name,"MOD"))
    return SCF_ALT;
  if (!StrICmp(name,"SHIFT"))
    return SCF_SHIFT;
  if (!StrICmp(name,"CTRL") || !StrICmp(name,"CONTROL"))
    return SCF_CTRL;
  return 0;
}

I64 TlKey(U8 *name)
{//scan code of a key name from the config, -1 when unknown
  if (!StrICmp(name,"Return") || !StrICmp(name,"Enter"))
    return SC_ENTER;
  if (!StrICmp(name,"left"))
    return SC_CURSOR_LEFT;
  if (!StrICmp(name,"right"))
    return SC_CURSOR_RIGHT;
  if (!StrICmp(name,"up"))
    return SC_CURSOR_UP;
  if (!StrICmp(name,"down"))
    return SC_CURSOR_DOWN;
  if (StrLen(name)==1)
    return Char2ScanCode(ToUpper(*name)) & 0xFF;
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
    if (*mods=='$$')
      mods=tl_var;
    for (w=mods;*w;) {	//mods are space or + separated words
      U8 word[16];
      I64 k=0;
      while (*w && *w!=' ' && *w!='+' && k<15)
        word[k++]=*w++;
      word[k]=0;
      while (*w==' ' || *w=='+')
        w++;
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

U0 TlLayout()
{//dwindle: the first window takes half, the rest split the other half, turn by turn
  I64 i,l=tl_gaps_out,top=tl_gaps_out+1,r=TEXT_COLS-1-tl_gaps_out,b=TEXT_ROWS-1-tl_gaps_out,cnt=0,k=0,mid;
  for (i=0;i<tl_n;i++) {
    if (tl_wsof[i]==tl_ws) {
      LBts(&tl_win[i]->display_flags,DISPLAYf_SHOW);
      cnt++;
    } else
      LBtr(&tl_win[i]->display_flags,DISPLAYf_SHOW);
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
}

CTask *TlFocused()
{
  CTask *t=sys_focus_task;
  if (TlFind(t)>=0)
    return t;
  return NULL;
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

U0 TlDispatch(U8 *disp,U8 *arg)
{
  CTask *f=TlFocused;
  I64 i;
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
    Spawn(&UserCmdLine,,"Term");	//shortcut: exec always opens a terminal; upgrade to run the command in arg
}

Bool TlKeyFilter(I64 ch,I64 sc)
{//key filter: runs a bind and eats the key
  I64 i,mods=sc&(SCF_ALT|SCF_SHIFT|SCF_CTRL);
  if (!(sc&SCF_KEY_UP) && mods&SCF_ALT)
    for (i=0;i<tl_nb;i++)
      if (tl_bind[i].sc==(sc&0xFF) && tl_bind[i].mods==mods) {
        TlDispatch(tl_bind[i].disp,tl_bind[i].arg);
        return TRUE;
      }
  return FALSE;
}

U0 TlTask(I64)
{
  I64 seen=-1;
  while (TRUE) {
    TlSync;
    if (seen!=tl_gen) {
      seen=tl_gen;
      TlLayout;
    }
    Sleep(50);
  }
}

U0 TileStop()
{
  I64 i;
  if (tl_kd) {
    KeyDevRem(tl_kd);
    tl_kd=NULL;
  }
  if (tl_task) {
    Kill(tl_task);
    tl_task=NULL;
  }
  for (i=0;i<tl_n;i++)
    LBts(&tl_win[i]->display_flags,DISPLAYf_SHOW);
  tl_n=0;
}

U0 TileStart(U8 *conf="C:/Sun/Tile/hyprland.conf")
{
  if (tl_task)
    TileStop;
  TlLoadConf(conf);
  tl_ws=1;tl_gen++;
  tl_kd=KeyDevAdd(&TlKeyFilter,0x60000000,FALSE);
  tl_task=Spawn(&TlTask,NULL,"Tiling WM");
}
