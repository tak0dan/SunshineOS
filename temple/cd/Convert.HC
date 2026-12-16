//Converts this TempleOS from the CD it is run from:  #include "T:/Convert.HC";
//__DIR__ is empty at the root of a drive, so take the drive from the file name.
#exe {Drv(*Fs->last_cc->lex_include_stk->full_name);};
#include "/Lib"
U8 *temple_cd=MStrPrint("%C:",Drv2Let);
TempleConvert(temple_cd,"C:");
Free(temple_cd);
Cd("C:/Home");
