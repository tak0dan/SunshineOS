# Sunshine OS Polaris edition (privacy-hardened)

Polaris is an XFCE edition with ASCII-art wallpapers, pentest tools, a default-deny firewall and
Tor-routed traffic with bridge selection. The wording matters: this is **privacy-hardened, not anonymous**.
Tor hides your address from the sites you visit; it does not hide what you log in to, your browser
fingerprint, your clock, or mistakes. Do not rely on it as Tails does (Tails also amnesia-boots and sandboxes apps).

Nothing here starts by itself. `tor.service` and `sunshine-polaris.service` are not enabled by the package;
`sudo sunshine-polaris on` enables them.

## The command

    sunshine-polaris status [--short]
    sudo sunshine-polaris on [--session] [--timeout N] [--no-rollback]
    sudo sunshine-polaris off
    sudo sunshine-polaris lab on [--open] | lab off
    sudo sunshine-polaris bridges obfs4|snowflake|webtunnel [FILE] | custom FILE | none
    sudo sunshine-polaris newnym
    sunshine-polaris check        # contacts check.torproject.org through Tor, only when you run it
    sunshine-polaris ruleset [--lab off|lan|open] [--validate]
    sunshine-polaris desktop      # copy the Polaris XFCE defaults into an existing home

### Private mode (`on`)

An nftables table `inet sunshine_polaris` (generated from `/usr/share/sunshine/polaris/ruleset.nft.in`,
written to `/var/lib/sunshine-polaris/ruleset.nft`, checked with `nft -c` before loading):

* only the `tor` user may reach the Internet directly;
* all other TCP is redirected to Tor's TransPort (127.0.0.1:9040), DNS (UDP 53) to Tor's DNSPort (127.0.0.1:5353);
* IPv6, other UDP and ICMP leaving the machine are dropped; nothing is accepted from outside except answers;
* kill switch: when tor is not running nothing leaves (the redirect has no listener, the rest is dropped);
* DHCP is allowed so the machine can get an address. NTP is not: UDP cannot go through Tor, keep the clock right
  (Tor refuses a clock that is hours off). Docker/Podman networking through the forward chain is dropped as well.

`on` waits up to `--timeout` seconds (90) for Tor to report "Bootstrapped 100%". If it does not, the previous firewall
state is restored (saved in `/var/lib/sunshine-polaris/previous.nft`) so that a broken Tor setup cannot lock you out while
you are working at the machine. `--no-rollback` keeps everything blocked instead. At **boot** there is no rollback: the
table is loaded and tor started (fail closed).

### Hardening and the role bundles

    sudo sunshine-polaris harden on [--crypto strict-client|strict|hybrid|keep]
    sudo sunshine-polaris harden off
    sunshine-polaris harden status

The package runs `harden on` when it is installed. It turns on AppArmor (adds `lsm=landlock,lockdown,yama,integrity,apparmor,bpf`
to the kernel line in `/etc/default/grub` and regenerates the menu) and auditd (rules for accounts, sudo, SSH, this firewall and
kernel modules in `/etc/audit/rules.d/60-sunshine-polaris.rules`; read them with `sudo ausearch -k polaris`), and selects a
post-quantum profile of `sunshine-crypto`: `strict-client` by default (outgoing SSH is post-quantum only, browsing is unchanged).
`--crypto strict` also refuses classical-only websites; it is a choice, not a default. AppArmor needs one reboot. The installer
rewrites the kernel line after the package is installed, so `sunshine-polaris-harden.service` puts the option back at the first boot.
Not verified on real hardware: the whole path was tested with fakes only.

The tool sets are **moons** of Polaris, ticked next to its description on the Starmap: **Web**, **Network**, **Forensics** and
**OSINT**. They install official-repository packages only (the extra BlackArch tools stay behind `blackarch`) and need the network.

### Lab mode

Pentest tools cannot scan the Internet through Tor (no UDP, no ICMP, no raw SYN scans; `nmap -sT -Pn` works but slowly).
`lab on` accepts the local ranges directly, in both directions (listeners, reverse shells), and prints a warning:
10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16, or your own list in `/etc/sunshine/polaris/lan-ranges`
(IPv4 only, global ranges are refused). DNS still goes through Tor. The Internet stays Tor-only unless you pass `--open`,
which allows direct Internet access and is clearly marked as such in the warning and in the panel.

### Bridges

`bridges obfs4|snowflake|webtunnel [FILE]` writes `/etc/sunshine/polaris/torrc.d/20-bridges.conf` (`UseBridges 1`,
`ClientTransportPlugin <transport> exec <client>`, `Bridge ...`) and restarts tor if it runs. Bridge lines come from FILE, or
`/etc/sunshine/polaris/bridges.d/<transport>.txt`, or (snowflake only) the default lines shipped in
`/usr/share/sunshine/polaris/bridges/snowflake.txt`. obfs4 and webtunnel bridges are secret per user: get lines from
https://bridges.torproject.org or bridges@torproject.org. Needed clients (upstream packages): `lyrebird-proxy` (or
`obfs4proxy`) for obfs4, `snowflake-pt-client` for snowflake, `webtunnel-client-bin` for webtunnel.

### How tor is configured

Arch's `/etc/tor/torrc` has its `%include` line commented out. The package therefore adds
`/usr/lib/systemd/system/tor.service.d/10-sunshine-polaris.conf`, which starts tor with
`/usr/share/sunshine/polaris/torrc`; that wrapper includes `/etc/tor/torrc`, adds TransPort, DNSPort and a control socket
(`/var/lib/tor/control.sock`, cookie, root only) and includes the folder `/etc/sunshine/polaris/torrc.d`.

## Other defaults

* `/usr/lib/sysctl.d/60-sunshine-polaris.conf`: dmesg_restrict, kptr_restrict, unprivileged bpf off, ptrace_scope 1, protected_* and more.
* `/usr/lib/NetworkManager/conf.d/90-sunshine-polaris.conf`: random MAC (scan and connection), no hostname from or to DHCP, no connectivity check.
* XFCE: dark Adwaita with the Sunshine palette (accent #ff9654, background #1d1526), Sunshine orange icons; panel, terminal
  colours and wallpaper are kept in `/usr/share/sunshine/polaris/skel` (never in `/etc/skel`). Installing the package copies them into every existing home that lacks them; for another user run `sunshine-polaris desktop`.
* Applications menu category "Polaris" with launchers; the panel shows the Tor/firewall state (genmon plugin).

## Tested

Run in a systemd container with a real Tor (see tests/integration.sh): private mode routes plain TCP through Tor (IsTor true), DNS goes through Tor, IPv6 and other UDP are dropped, stopping tor leaves no route out (kill switch), lab mode reaches the local network while the Internet stays on Tor, `off` restores direct traffic, and a failed start rolls back. Not tested: bridges with real pluggable transports, boot-time start, the XFCE defaults on a real session.
