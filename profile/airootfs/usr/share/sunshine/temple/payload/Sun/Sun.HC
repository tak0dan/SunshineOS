//Sunshine additions for TempleOS (C:/Sun).  Networking is off until SunNet; is run.
//The desktop is Temple DE (stock TempleOS, nothing added) until SunDesktop("tiling"); is run.
U0 SunNet()
{//switch the network on (PCNet, DHCP) and load the package manager
  Adam("#include \"C:/Sun/Net/Load.HC\";");	//in the Adam task, so closing this window never frees the code
  Adam("Netcfg;");
  Adam("#include \"C:/Sun/Pkg/Pkg.HC\";");
}

U8 *SunDesktopNow()
{//the saved choice: "temple" (default) or "tiling"
  U8 *t;
  if (!FileFind("C:/Sun/Desktop.TXT",NULL,FUF_JUST_FILES))
    return StrNew("temple");
  t=FileRead("C:/Sun/Desktop.TXT");
  if (!StrNCmp(t,"tiling",6)) {
    Free(t);
    return StrNew("tiling");
  }
  Free(t);
  return StrNew("temple");
}

U0 SunDesktop(U8 *which=NULL)
{//SunDesktop("tiling") starts the tiling manager now and at every boot; SunDesktop("temple") stops it and returns to the stock desktop
  U8 *now;
  if (!which) {
    now=SunDesktopNow;
    "SUNDESKTOP %s\n",now;
    Free(now);
    return;
  }
  if (!StrCmp(which,"tiling")) {
    Adam("#include \"C:/Sun/Tile/Tile.HC\";TileStart;");	//in the Adam task: closing the terminal that ran this must not free the window manager
  } else if (!StrCmp(which,"temple")) {
    if (FileFind("C:/Sun/Tile/Tile.HC",NULL,FUF_JUST_FILES))
      Adam("#include \"C:/Sun/Tile/Tile.HC\";TileStop;");
  } else {
    "SUNDESKTOP-FAIL use \"temple\" or \"tiling\"\n";
    return;
  }
  FileWrite("C:/Sun/Desktop.TXT",which,StrLen(which));
  "SUNDESKTOP %s\n",which;
}

//Boot: networking stays off; the saved desktop is started
{
  U8 *d=SunDesktopNow;
  if (!StrCmp(d,"tiling"))
    SunDesktop("tiling");
  Free(d);
}
