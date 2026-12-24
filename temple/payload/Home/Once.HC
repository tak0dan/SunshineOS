//Boot of the converted system, from the stock Once.HC (it is run by the first terminal after boot).
//The stock file asks "Take Tour" on every boot from the hard drive and waits for the answer, which stops an
//unattended start (the hosted Temple). The tour is still there: Cd("::/Misc/Tour");InFile("Tour");
//Undo restores the stock behaviour (the conversion removes this file).
U0 Tmp()
{
  OnceExe;
  "Tip of the Day\n";
  TipOfDay;
  Type("::/Doc/Customize.DD");
}

Tmp;
