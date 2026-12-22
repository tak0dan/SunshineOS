# Donor code in `temple/payload`

Every transplanted file, its origin and its pinned commit. All donors are public domain / Unlicense; the licence text is kept in `temple/payload/Sun/Net/LICENSE-Shrine`.

| Payload file | Origin | Pinned commit | Changes |
|---|---|---|---|
| `Sun/Net/NetFifo.HC` `Ethernet.HC` `Arp.HC` `IPv4.HC` `Icmp.HC` `Tcp.HC` `Udp.HC` `Dns.HC` `Dhcp.HC` `NetHandlerTask.HC` `Netcfg.HC` `Socket.HC` `Url.HC` `UrlParse.HC` `Http.HC` `Pci.HC` | Shrine (minexew/Shrine) `Adam/Net/`, `Adam/HwSupp/` | `348386b5ca17237bfe340ab143da27859b6ef507` | include paths `::/Adam/...` become `C:/Sun/Net/...` |
| `Sun/Net/PCNet.HC` | Shrine `Adam/HwSupp/PCNet.HC` | same | include paths only |
| `Sun/Net/NativeSocket.HC` | Shrine `Adam/Net/NativeSocket.HC` | same | include paths; `create_connection` connects to a dotted-quad host without DNS and initialises `res` (the original freed an uninitialised pointer after a failed lookup) |
| `Sun/Net/Load.HC` | ours, replaces Shrine `Adam/Net/MakeNet.HC` | n/a | loads the stack at run time (`SunNet;`) instead of compiling it into the kernel |

Not from donors, written for Temple: `Sun/Sun.HC`, `Sun/Pkg/*` (the Shrine `Apps/Pkg.HC` manifest idea was not reused: a hash-pinned index replaced it), `Sun/Tile/*`, `Home/HomeSys.HC`.
Fetched at the user's request and never stored in this repository: TOOM (no licence), Freedoom data.
