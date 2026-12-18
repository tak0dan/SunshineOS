# Sun install matrix (TODO 06), 2026-12-16

ISO: release-2026c/src/SunshineOS/out/archive/sunshineos-2026.12.16-zstd1-baseline.iso (sha256 cdb745d6...e0b8e9, commit 217067f). Not rebuilt.
Harness: branch test/suns-matrix-2026c, worktree /home/tak_0/Projects/sunshine-elephant/matrix-wt (b2b4747, on main df9420c).
Every result so far belongs to that baseline ISO (field "iso" per line in the results file). main has since moved to df9420c
(end-4 and Plasma theme handling removed from sunshine-update/base); those changes are NOT in the tested ISO.
The host rebooted 2026-12-16 21:07 and stopped the runner after 29 results; it was restarted 12-17.
A "pass" means: text installer (sunshine-install) in QEMU reached SUNSHINE_INSTALL_OK and the live-side checks passed
(flavor/moons metadata, home, kernel, pacman -Dk, boot file), or an expected rejection with no disk writes.
It does NOT cover booting the installed system, features, failed units, sunshine-doctor, pacman -Qkk or an update dry run.

Files: 130-sun-matrix-results.jsonl (one line per case), 130-order.jsonl (run order), 130-runner.out.
Resume: cd matrix-wt && python3 -u test/run_install_matrix.py ISO ../research/130-order.jsonl --results ../research/130-sun-matrix-results.jsonl

## Result

301 of 301 cases PASS, 0 FAIL, on the baseline ISO only (160 expected rejections, 141 expected installs; seven Arch Suns, ext4/btrfs, UEFI/BIOS, encryption, swap file/none/zram, 4 password kinds, 20/40/80 GiB, Betelgeuse moon sets). Four harness ERRORs (0086, 0092, 0157, 0159, 0161, 0212 were each retried and passed). Not tested: Eirwen, Midra/Priorus, Temple; booting installed systems; features, failed units, sunshine-doctor, pacman -Qkk, update dry run; network faults; any ISO built from main df9420c or later; moons other than Betelgeuse's.

## Defects

1. Harness (fixed on branch): an exception in one case (no ssh, VM start failure) aborted the whole matrix, with no resume support.

2. Harness: qvm.py live-ssh binds fixed port 8765 on localhost; another agent's process held it once (case-0086 ERROR, 12-17 12:02). Not an install failure; ERROR cases are rerun after the pass finishes. Fix: use an ephemeral port.

3. Harness: qvm.py live-ssh clicks fixed screen ratios and is flaky (4 of ~280 launches: 0157, 0159, 0161, 0212 'no ssh'; all passed on rerun, not fixed, mitigated by the retry-ERROR resume): case-0157 ERROR "no ssh" (12-17 15:5x), not an install result; rerun after the pass. Port defect 2 was fixed in b-commit on the branch (qvm: free port); case-0086 and 0092 passed on rerun.

<!-- TABLE -->
Run: PASS=301 FAIL=0 ERROR=0 NOT RUN=0 of 301

## Per sun (passed / failed / harness error / not run)

| sun | install expected: pass/fail/err/not run | rejection expected: pass/fail/err/not run |
|---|---|---|
| sirius | 17/0/0/0 | 23/0/0/0 |
| betelgeuse | 22/0/0/0 | 35/0/0/0 |
| capella | 21/0/0/0 | 21/0/0/0 |
| polaris | 15/0/0/0 | 25/0/0/0 |
| canopus | 22/0/0/0 | 21/0/0/0 |
| sol | 27/0/0/0 | 17/0/0/0 |
| eliz | 17/0/0/0 | 18/0/0/0 |

## Cases

Evidence: cases 1-24 in release-2026c/src/SunshineOS/test/matrix-logs/, the rest in matrix-wt/test/matrix-logs/ (<id>.log).

| case | sun | fs | fw | enc | swap | pw | disk | moons | expected | result | s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0001 | sirius | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0002 | betelgeuse | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0003 | capella | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0004 | polaris | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0005 | canopus | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0006 | sol | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0007 | eliz | btrfs | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0008 | sirius | ext4 | uefi | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0009 | sirius | btrfs | bios | off | none | short | 20 | none | disk-too-small | PASS |  |
| 0010 | sirius | btrfs | uefi | on | none | short | 20 | none | disk-too-small | PASS |  |
| 0011 | sirius | btrfs | uefi | off | zram | short | 20 | none | disk-too-small | PASS |  |
| 0012 | sirius | btrfs | uefi | off | file | short | 20 | none | disk-too-small | PASS |  |
| 0013 | sirius | btrfs | uefi | off | none | long | 20 | none | disk-too-small | PASS |  |
| 0014 | sirius | btrfs | uefi | off | none | special | 20 | none | disk-too-small | PASS |  |
| 0015 | sirius | btrfs | uefi | off | none | empty | 20 | none | empty-password | PASS |  |
| 0016 | sirius | btrfs | uefi | off | none | short | 40 | none | install | PASS |  |
| 0017 | sirius | btrfs | uefi | off | none | short | 80 | none | install | PASS |  |
| 0018 | betelgeuse | btrfs | uefi | off | none | empty | 20 | none | empty-password | PASS |  |
| 0019 | canopus | btrfs | bios | on | file | short | 80 | none | install | PASS |  |
| 0020 | eliz | ext4 | bios | off | zram | special | 40 | none | install | PASS |  |
| 0021 | polaris | ext4 | uefi | on | none | long | 80 | none | install | PASS |  |
| 0022 | sol | ext4 | bios | off | file | long | 20 | none | disk-too-small | PASS |  |
| 0023 | sirius | btrfs | uefi | on | zram | special | 20 | none | disk-too-small | PASS |  |
| 0024 | capella | btrfs | uefi | on | file | empty | 40 | none | empty-password | PASS |  |
| 0025 | capella | ext4 | bios | off | none | short | 40 | none | install | PASS | 1372.2 |
| 0026 | canopus | ext4 | bios | off | zram | empty | 80 | none | empty-password | PASS | 95.8 |
| 0027 | betelgeuse | btrfs | bios | on | zram | long | 40 | none | install | PASS | 555.7 |
| 0028 | eliz | btrfs | uefi | on | none | short | 20 | none | disk-too-small | PASS | 102.3 |
| 0029 | sol | btrfs | uefi | on | none | special | 80 | none | install | PASS | 422.2 |
| 0030 | polaris | btrfs | bios | off | file | special | 20 | none | disk-too-small | PASS | 117.4 |
| 0031 | sirius | ext4 | bios | off | zram | short | 80 | none | install | PASS | 485.8 |
| 0032 | canopus | btrfs | uefi | on | none | special | 40 | none | install | PASS | 525.7 |
| 0033 | betelgeuse | ext4 | uefi | off | file | short | 80 | none | install | PASS | 566.1 |
| 0034 | capella | btrfs | bios | off | zram | special | 20 | none | disk-too-small | PASS | 102.4 |
| 0035 | sirius | ext4 | bios | off | file | empty | 40 | none | empty-password | PASS | 95.2 |
| 0036 | polaris | ext4 | uefi | off | zram | empty | 40 | none | empty-password | PASS | 95.3 |
| 0037 | eliz | btrfs | uefi | off | file | long | 80 | none | install | PASS | 407.5 |
| 0038 | sol | btrfs | uefi | off | zram | empty | 40 | none | empty-password | PASS | 95.2 |
| 0039 | canopus | btrfs | bios | off | zram | long | 20 | none | disk-too-small | PASS | 102.3 |
| 0040 | capella | ext4 | uefi | on | file | long | 80 | none | install | PASS | 558.9 |
| 0041 | sirius | ext4 | bios | off | none | long | 80 | none | install | PASS | 491.0 |
| 0042 | betelgeuse | btrfs | bios | on | file | special | 80 | none | install | PASS | 520.6 |
| 0043 | sol | ext4 | uefi | off | file | short | 80 | none | install | PASS | 477.4 |
| 0044 | polaris | ext4 | bios | off | file | short | 80 | none | install | PASS | 581.4 |
| 0045 | eliz | ext4 | uefi | off | none | empty | 20 | none | empty-password | PASS | 95.1 |
| 0046 | betelgeuse | btrfs | uefi | off | none | short | 20 | luna | disk-too-small | PASS | 111.9 |
| 0047 | betelgeuse | btrfs | uefi | off | none | short | 20 | io | disk-too-small | PASS | 112.1 |
| 0048 | betelgeuse | btrfs | uefi | off | none | short | 20 | titan | disk-too-small | PASS | 112.6 |
| 0049 | betelgeuse | btrfs | uefi | off | none | short | 20 | europa | disk-too-small | PASS | 110.4 |
| 0050 | betelgeuse | btrfs | uefi | off | none | short | 20 | ganymede | disk-too-small | PASS | 111.8 |
| 0051 | betelgeuse | btrfs | uefi | off | none | short | 20 | triton | disk-too-small | PASS | 110.0 |
| 0052 | betelgeuse | btrfs | uefi | off | none | short | 20 | antares | disk-too-small | PASS | 114.9 |
| 0053 | betelgeuse | btrfs | uefi | off | none | short | 20 | luna,io | disk-too-small | PASS | 115.4 |
| 0054 | betelgeuse | btrfs | uefi | off | none | short | 20 | titan,europa,ganymede | disk-too-small | PASS | 120.9 |
| 0055 | betelgeuse | btrfs | uefi | off | none | short | 20 | luna,io,titan,europa,ganymede,triton,antares | disk-too-small | PASS | 139.9 |
| 0056 | sol | ext4 | bios | off | zram | short | 80 | none | install | PASS | 468.3 |
| 0057 | sirius | ext4 | uefi | off | none | short | 80 | none | install | PASS | 487.9 |
| 0058 | polaris | ext4 | uefi | on | none | short | 40 | none | install | PASS | 661.4 |
| 0059 | betelgeuse | btrfs | bios | off | zram | empty | 80 | luna,io | empty-password | PASS | 95.1 |
| 0060 | sol | ext4 | uefi | on | none | special | 20 | none | disk-too-small | PASS | 100.6 |
| 0061 | capella | ext4 | uefi | off | file | special | 20 | none | disk-too-small | PASS | 101.9 |
| 0062 | betelgeuse | btrfs | uefi | off | none | empty | 40 | luna,io,titan,europa,ganymede,triton,antares | empty-password | PASS | 95.0 |
| 0063 | polaris | ext4 | bios | on | none | empty | 40 | none | empty-password | PASS | 95.4 |
| 0064 | sol | ext4 | uefi | off | file | short | 40 | none | install | PASS | 480.5 |
| 0065 | capella | btrfs | bios | off | file | empty | 80 | none | empty-password | PASS | 95.1 |
| 0066 | capella | ext4 | uefi | off | zram | long | 20 | none | disk-too-small | PASS | 102.6 |
| 0067 | polaris | btrfs | uefi | off | none | long | 80 | none | install | PASS | 551.9 |
| 0068 | eliz | ext4 | bios | on | file | empty | 40 | none | empty-password | PASS | 95.3 |
| 0069 | betelgeuse | ext4 | uefi | off | zram | long | 40 | luna,io,titan,europa,ganymede,triton,antares | selected-packages-too-large | PASS | 140.1 |
| 0070 | polaris | btrfs | bios | on | zram | short | 40 | none | install | PASS | 563.7 |
| 0071 | sol | btrfs | uefi | off | file | long | 80 | none | install | PASS | 443.2 |
| 0072 | sol | ext4 | bios | off | zram | special | 40 | none | install | PASS | 477.9 |
| 0073 | capella | ext4 | uefi | on | none | long | 80 | none | install | PASS | 575.8 |
| 0074 | polaris | ext4 | uefi | off | file | long | 40 | none | install | PASS | 650.3 |
| 0075 | eliz | btrfs | bios | off | file | short | 40 | none | install | PASS | 405.4 |
| 0076 | eliz | ext4 | uefi | on | file | short | 40 | none | install | PASS | 542.6 |
| 0077 | betelgeuse | ext4 | uefi | off | none | empty | 40 | io | empty-password | PASS | 95.1 |
| 0078 | polaris | btrfs | bios | off | none | short | 80 | none | install | PASS | 633.1 |
| 0079 | sol | ext4 | uefi | on | file | long | 40 | none | install | PASS | 669.1 |
| 0080 | sirius | ext4 | bios | off | file | special | 20 | none | disk-too-small | PASS | 101.6 |
| 0081 | canopus | btrfs | uefi | off | zram | empty | 20 | none | empty-password | PASS | 95.2 |
| 0082 | eliz | btrfs | uefi | off | file | special | 40 | none | install | PASS | 473.3 |
| 0083 | capella | btrfs | bios | off | none | special | 40 | none | install | PASS | 434.3 |
| 0084 | canopus | ext4 | bios | off | zram | short | 80 | none | install | PASS | 601.7 |
| 0085 | eliz | ext4 | bios | off | file | short | 80 | none | install | PASS | 549.1 |
| 0086 | sirius | btrfs | uefi | on | none | long | 80 | none | install | PASS | 511.7 |
| 0087 | betelgeuse | btrfs | uefi | on | zram | special | 40 | triton | install | PASS | 650.4 |
| 0088 | capella | btrfs | uefi | off | file | short | 20 | none | disk-too-small | PASS | 101.8 |
| 0089 | polaris | btrfs | bios | off | file | short | 20 | none | disk-too-small | PASS | 115.8 |
| 0090 | eliz | ext4 | uefi | on | none | short | 80 | none | install | PASS | 495.3 |
| 0091 | polaris | ext4 | bios | off | none | special | 20 | none | disk-too-small | PASS | 116.9 |
| 0092 | capella | ext4 | uefi | off | file | short | 40 | none | install | PASS | 623.3 |
| 0093 | sirius | btrfs | uefi | on | zram | long | 40 | none | install | PASS | 482.7 |
| 0094 | capella | ext4 | bios | on | none | short | 20 | none | disk-too-small | PASS | 101.9 |
| 0095 | betelgeuse | ext4 | bios | off | zram | short | 20 | luna,io | disk-too-small | PASS | 115.6 |
| 0096 | sol | btrfs | bios | on | zram | short | 40 | none | install | PASS | 464.6 |
| 0097 | sol | btrfs | bios | off | file | long | 40 | none | install | PASS | 461.0 |
| 0098 | polaris | btrfs | uefi | off | file | long | 40 | none | install | PASS | 613.5 |
| 0099 | capella | btrfs | uefi | off | file | empty | 80 | none | empty-password | PASS | 95.0 |
| 0100 | betelgeuse | btrfs | bios | on | none | special | 40 | luna,io,titan,europa,ganymede,triton,antares | install | PASS | 837.7 |
| 0101 | betelgeuse | ext4 | bios | off | file | short | 40 | none | install | PASS | 595.6 |
| 0102 | capella | ext4 | uefi | on | zram | short | 20 | none | disk-too-small | PASS | 102.0 |
| 0103 | sirius | ext4 | uefi | on | none | empty | 20 | none | empty-password | PASS | 95.2 |
| 0104 | eliz | btrfs | bios | on | none | long | 20 | none | disk-too-small | PASS | 101.9 |
| 0105 | eliz | ext4 | uefi | off | none | empty | 80 | none | empty-password | PASS | 96.0 |
| 0106 | sirius | ext4 | bios | on | file | long | 80 | none | install | PASS | 523.5 |
| 0107 | betelgeuse | ext4 | uefi | off | zram | special | 80 | luna | install | PASS | 575.5 |
| 0108 | polaris | btrfs | uefi | off | zram | special | 20 | none | disk-too-small | PASS | 116.1 |
| 0109 | canopus | btrfs | uefi | on | zram | empty | 40 | none | empty-password | PASS | 95.2 |
| 0110 | canopus | ext4 | uefi | off | none | special | 40 | none | install | PASS | 556.6 |
| 0111 | sirius | btrfs | bios | on | none | special | 20 | none | disk-too-small | PASS | 102.0 |
| 0112 | sol | ext4 | bios | off | none | short | 20 | none | disk-too-small | PASS | 99.8 |
| 0113 | canopus | ext4 | bios | off | none | long | 20 | none | disk-too-small | PASS | 102.2 |
| 0114 | polaris | ext4 | uefi | on | none | long | 20 | none | disk-too-small | PASS | 116.0 |
| 0115 | canopus | ext4 | uefi | off | file | short | 80 | none | install | PASS | 607.6 |
| 0116 | eliz | ext4 | uefi | on | none | short | 20 | none | disk-too-small | PASS | 102.2 |
| 0117 | sirius | btrfs | uefi | on | file | special | 80 | none | install | PASS | 459.0 |
| 0118 | capella | ext4 | bios | on | none | empty | 40 | none | empty-password | PASS | 95.2 |
| 0119 | capella | ext4 | bios | off | file | short | 80 | none | install | PASS | 558.4 |
| 0120 | sol | ext4 | bios | on | zram | short | 40 | none | install | PASS | 590.8 |
| 0121 | canopus | ext4 | bios | off | zram | special | 40 | none | install | PASS | 586.7 |
| 0122 | sirius | ext4 | uefi | off | zram | special | 20 | none | disk-too-small | PASS | 101.5 |
| 0123 | betelgeuse | ext4 | bios | on | zram | empty | 40 | antares | empty-password | PASS | 95.9 |
| 0124 | canopus | btrfs | uefi | off | none | empty | 80 | none | empty-password | PASS | 95.1 |
| 0125 | polaris | btrfs | uefi | on | file | short | 40 | none | install | PASS | 895.1 |
| 0126 | polaris | ext4 | uefi | off | none | long | 20 | none | disk-too-small | PASS | 116.5 |
| 0127 | sol | btrfs | bios | on | file | special | 40 | none | install | PASS | 469.9 |
| 0128 | polaris | btrfs | uefi | off | file | short | 40 | none | install | PASS | 795.5 |
| 0129 | canopus | btrfs | uefi | on | zram | long | 20 | none | disk-too-small | PASS | 102.2 |
| 0130 | eliz | ext4 | bios | on | zram | special | 80 | none | install | PASS | 607.6 |
| 0131 | canopus | btrfs | uefi | off | none | long | 80 | none | install | PASS | 607.2 |
| 0132 | betelgeuse | ext4 | uefi | off | none | short | 40 | triton | install | PASS | 573.0 |
| 0133 | sol | btrfs | bios | on | none | empty | 20 | none | empty-password | PASS | 95.3 |
| 0134 | sirius | ext4 | uefi | on | file | empty | 20 | none | empty-password | PASS | 95.4 |
| 0135 | canopus | btrfs | bios | on | file | special | 20 | none | disk-too-small | PASS | 103.3 |
| 0136 | polaris | ext4 | uefi | on | zram | long | 20 | none | disk-too-small | PASS | 119.4 |
| 0137 | eliz | btrfs | bios | off | none | special | 80 | none | install | PASS | 471.7 |
| 0138 | canopus | ext4 | uefi | on | file | empty | 20 | none | empty-password | PASS | 95.5 |
| 0139 | betelgeuse | btrfs | bios | off | file | special | 40 | europa | install | PASS | 547.9 |
| 0140 | polaris | ext4 | uefi | on | none | short | 20 | none | disk-too-small | PASS | 117.9 |
| 0141 | eliz | btrfs | uefi | off | none | special | 20 | none | disk-too-small | PASS | 102.5 |
| 0142 | eliz | btrfs | bios | off | file | empty | 40 | none | empty-password | PASS | 95.1 |
| 0143 | polaris | btrfs | uefi | on | file | empty | 40 | none | empty-password | PASS | 95.3 |
| 0144 | capella | btrfs | bios | on | file | long | 40 | none | install | PASS | 545.6 |
| 0145 | capella | btrfs | bios | on | none | special | 80 | none | install | PASS | 550.1 |
| 0146 | capella | btrfs | bios | off | zram | empty | 40 | none | empty-password | PASS | 95.2 |
| 0147 | sol | ext4 | bios | on | none | empty | 80 | none | empty-password | PASS | 95.3 |
| 0148 | betelgeuse | ext4 | bios | off | file | short | 20 | antares | disk-too-small | PASS | 117.7 |
| 0149 | polaris | ext4 | bios | off | file | special | 20 | none | disk-too-small | PASS | 120.3 |
| 0150 | canopus | btrfs | uefi | off | file | short | 80 | none | install | PASS | 531.4 |
| 0151 | capella | ext4 | uefi | off | zram | long | 80 | none | install | PASS | 544.3 |
| 0152 | sol | btrfs | uefi | on | file | special | 40 | none | install | PASS | 490.6 |
| 0153 | sirius | ext4 | uefi | on | none | special | 40 | none | install | PASS | 597.6 |
| 0154 | betelgeuse | ext4 | uefi | on | none | special | 40 | luna,io | install | PASS | 670.2 |
| 0155 | polaris | btrfs | bios | on | file | long | 20 | none | disk-too-small | PASS | 118.4 |
| 0156 | capella | ext4 | bios | on | file | special | 40 | none | install | PASS | 626.5 |
| 0157 | capella | btrfs | bios | off | none | short | 40 | none | install | PASS | 803.4 |
| 0158 | eliz | ext4 | uefi | on | file | special | 40 | none | install | PASS | 542.0 |
| 0159 | capella | btrfs | bios | on | none | long | 40 | none | install | PASS | 534.3 |
| 0160 | betelgeuse | btrfs | uefi | on | none | long | 40 | luna | install | PASS | 541.2 |
| 0161 | eliz | ext4 | uefi | off | file | special | 80 | none | install | PASS | 516.2 |
| 0162 | eliz | btrfs | uefi | off | file | empty | 40 | none | empty-password | PASS | 97.4 |
| 0163 | betelgeuse | ext4 | bios | off | zram | empty | 20 | titan | empty-password | PASS | 95.5 |
| 0164 | capella | btrfs | uefi | on | none | short | 80 | none | install | PASS | 514.8 |
| 0165 | betelgeuse | btrfs | uefi | on | file | empty | 20 | luna,io,titan,europa,ganymede,triton,antares | empty-password | PASS | 97.6 |
| 0166 | polaris | ext4 | bios | off | zram | empty | 20 | none | empty-password | PASS | 95.5 |
| 0167 | betelgeuse | ext4 | uefi | off | none | empty | 40 | ganymede | empty-password | PASS | 98.4 |
| 0168 | polaris | btrfs | uefi | on | zram | special | 20 | none | disk-too-small | PASS | 119.5 |
| 0169 | sirius | btrfs | bios | off | none | long | 40 | none | install | PASS | 509.5 |
| 0170 | sol | btrfs | bios | off | zram | special | 20 | none | disk-too-small | PASS | 100.2 |
| 0171 | capella | btrfs | uefi | on | none | special | 80 | none | install | PASS | 528.4 |
| 0172 | sol | btrfs | bios | off | zram | short | 40 | none | install | PASS | 430.6 |
| 0173 | betelgeuse | ext4 | uefi | on | zram | special | 40 | none | install | PASS | 656.2 |
| 0174 | sol | ext4 | uefi | off | zram | special | 80 | none | install | PASS | 532.7 |
| 0175 | polaris | btrfs | bios | on | none | empty | 80 | none | empty-password | PASS | 95.5 |
| 0176 | eliz | ext4 | bios | off | file | long | 20 | none | disk-too-small | PASS | 103.1 |
| 0177 | capella | ext4 | bios | on | zram | empty | 80 | none | empty-password | PASS | 95.6 |
| 0178 | canopus | btrfs | uefi | off | file | special | 80 | none | install | PASS | 538.7 |
| 0179 | canopus | btrfs | bios | off | file | special | 20 | none | disk-too-small | PASS | 102.9 |
| 0180 | sol | btrfs | bios | off | none | empty | 80 | none | empty-password | PASS | 95.3 |
| 0181 | eliz | ext4 | bios | off | none | short | 80 | none | install | PASS | 522.3 |
| 0182 | sirius | ext4 | bios | off | zram | special | 80 | none | install | PASS | 493.6 |
| 0183 | polaris | ext4 | bios | off | none | special | 40 | none | install | PASS | 640.2 |
| 0184 | canopus | ext4 | uefi | off | file | special | 80 | none | install | PASS | 590.9 |
| 0185 | eliz | ext4 | bios | off | file | special | 20 | none | disk-too-small | PASS | 103.4 |
| 0186 | canopus | btrfs | uefi | off | none | empty | 40 | none | empty-password | PASS | 95.2 |
| 0187 | betelgeuse | ext4 | uefi | on | zram | long | 80 | europa | install | PASS | 637.5 |
| 0188 | sol | btrfs | bios | on | zram | long | 20 | none | disk-too-small | PASS | 101.1 |
| 0189 | canopus | btrfs | uefi | off | none | special | 40 | none | install | PASS | 503.2 |
| 0190 | sirius | btrfs | uefi | on | none | long | 20 | none | disk-too-small | PASS | 105.1 |
| 0191 | betelgeuse | btrfs | uefi | on | file | short | 20 | europa | disk-too-small | PASS | 111.6 |
| 0192 | betelgeuse | ext4 | uefi | on | file | long | 40 | triton | install | PASS | 759.3 |
| 0193 | betelgeuse | btrfs | bios | on | zram | long | 80 | antares | install | PASS | 675.0 |
| 0194 | polaris | btrfs | bios | off | zram | empty | 80 | none | empty-password | PASS | 95.1 |
| 0195 | betelgeuse | btrfs | uefi | on | none | empty | 20 | luna,io,titan,europa,ganymede,triton,antares | empty-password | PASS | 95.6 |
| 0196 | canopus | ext4 | uefi | on | none | special | 20 | none | disk-too-small | PASS | 104.6 |
| 0197 | canopus | btrfs | uefi | on | zram | long | 40 | none | install | PASS | 518.4 |
| 0198 | betelgeuse | ext4 | bios | on | none | empty | 20 | luna,io,titan,europa,ganymede,triton,antares | empty-password | PASS | 95.7 |
| 0199 | sol | ext4 | bios | on | zram | special | 20 | none | disk-too-small | PASS | 101.3 |
| 0200 | sol | ext4 | bios | off | zram | special | 80 | none | install | PASS | 478.8 |
| 0201 | betelgeuse | ext4 | bios | off | file | long | 80 | luna | install | PASS | 686.5 |
| 0202 | betelgeuse | btrfs | bios | off | file | empty | 20 | titan | empty-password | PASS | 95.3 |
| 0203 | canopus | ext4 | uefi | off | file | long | 20 | none | disk-too-small | PASS | 103.1 |
| 0204 | betelgeuse | btrfs | uefi | off | zram | long | 20 | triton | disk-too-small | PASS | 111.4 |
| 0205 | sol | btrfs | uefi | off | zram | short | 20 | none | disk-too-small | PASS | 101.3 |
| 0206 | sirius | ext4 | bios | off | none | empty | 80 | none | empty-password | PASS | 95.4 |
| 0207 | sirius | ext4 | uefi | on | file | short | 20 | none | disk-too-small | PASS | 103.0 |
| 0208 | canopus | ext4 | uefi | off | zram | special | 80 | none | install | PASS | 586.0 |
| 0209 | betelgeuse | btrfs | bios | on | zram | special | 20 | io | disk-too-small | PASS | 112.1 |
| 0210 | sol | btrfs | uefi | on | zram | special | 40 | none | install | PASS | 432.5 |
| 0211 | sol | btrfs | uefi | on | file | long | 80 | none | install | PASS | 427.0 |
| 0212 | eliz | btrfs | uefi | off | file | long | 40 | none | install | PASS | 430.8 |
| 0213 | eliz | btrfs | bios | on | file | empty | 80 | none | empty-password | PASS | 95.4 |
| 0214 | betelgeuse | btrfs | bios | on | zram | short | 20 | triton | disk-too-small | PASS | 110.3 |
| 0215 | sol | btrfs | bios | off | none | empty | 20 | none | empty-password | PASS | 95.3 |
| 0216 | canopus | ext4 | bios | on | file | long | 40 | none | install | PASS | 586.0 |
| 0217 | polaris | btrfs | uefi | off | zram | empty | 80 | none | empty-password | PASS | 96.0 |
| 0218 | eliz | btrfs | bios | on | file | special | 20 | none | disk-too-small | PASS | 105.4 |
| 0219 | capella | btrfs | bios | on | zram | short | 40 | none | install | PASS | 550.7 |
| 0220 | canopus | btrfs | uefi | on | none | empty | 20 | none | empty-password | PASS | 95.5 |
| 0221 | betelgeuse | btrfs | bios | on | none | long | 80 | luna,io | install | PASS | 961.6 |
| 0222 | polaris | btrfs | uefi | on | file | special | 80 | none | install | PASS | 571.4 |
| 0223 | sirius | btrfs | uefi | off | file | special | 20 | none | disk-too-small | PASS | 103.5 |
| 0224 | polaris | ext4 | uefi | off | zram | short | 20 | none | disk-too-small | PASS | 119.7 |
| 0225 | capella | btrfs | bios | off | none | long | 40 | none | install | PASS | 490.7 |
| 0226 | capella | btrfs | uefi | off | none | special | 20 | none | disk-too-small | PASS | 103.1 |
| 0227 | betelgeuse | btrfs | bios | on | zram | empty | 20 | antares | empty-password | PASS | 95.4 |
| 0228 | capella | btrfs | uefi | on | none | long | 20 | none | disk-too-small | PASS | 103.3 |
| 0229 | canopus | btrfs | bios | on | none | empty | 80 | none | empty-password | PASS | 95.5 |
| 0230 | betelgeuse | btrfs | uefi | on | zram | short | 80 | triton | install | PASS | 578.0 |
| 0231 | betelgeuse | ext4 | bios | on | none | special | 80 | europa | install | PASS | 832.6 |
| 0232 | capella | btrfs | uefi | off | file | special | 40 | none | install | PASS | 472.5 |
| 0233 | sol | btrfs | uefi | off | file | short | 20 | none | disk-too-small | PASS | 100.7 |
| 0234 | eliz | ext4 | bios | on | none | long | 80 | none | install | PASS | 570.3 |
| 0235 | polaris | ext4 | uefi | on | file | short | 20 | none | disk-too-small | PASS | 118.0 |
| 0236 | sol | btrfs | uefi | on | none | short | 20 | none | disk-too-small | PASS | 101.3 |
| 0237 | polaris | ext4 | bios | off | file | long | 20 | none | disk-too-small | PASS | 118.4 |
| 0238 | sirius | ext4 | uefi | off | file | short | 40 | none | install | PASS | 499.7 |
| 0239 | sirius | ext4 | bios | on | zram | empty | 40 | none | empty-password | PASS | 95.4 |
| 0240 | capella | btrfs | uefi | off | file | short | 40 | none | install | PASS | 481.1 |
| 0241 | capella | ext4 | uefi | on | file | short | 40 | none | install | PASS | 583.9 |
| 0242 | betelgeuse | btrfs | uefi | off | none | special | 20 | europa | disk-too-small | PASS | 111.7 |
| 0243 | polaris | btrfs | bios | off | zram | long | 40 | none | install | PASS | 560.4 |
| 0244 | sol | btrfs | uefi | off | none | special | 80 | none | install | PASS | 415.7 |
| 0245 | sol | ext4 | bios | on | none | short | 20 | none | disk-too-small | PASS | 101.7 |
| 0246 | sol | btrfs | bios | off | zram | long | 40 | none | install | PASS | 419.1 |
| 0247 | canopus | ext4 | bios | on | none | short | 80 | none | install | PASS | 594.7 |
| 0248 | capella | btrfs | uefi | on | file | short | 20 | none | disk-too-small | PASS | 103.3 |
| 0249 | betelgeuse | btrfs | uefi | off | zram | empty | 40 | luna,io | empty-password | PASS | 95.3 |
| 0250 | canopus | btrfs | uefi | on | none | short | 40 | none | install | PASS | 544.6 |
| 0251 | canopus | ext4 | bios | on | zram | short | 80 | none | install | PASS | 630.0 |
| 0252 | canopus | ext4 | uefi | off | file | short | 40 | none | install | PASS | 575.4 |
| 0253 | sol | btrfs | uefi | off | file | special | 40 | none | install | PASS | 594.1 |
| 0254 | canopus | ext4 | uefi | on | none | empty | 80 | none | empty-password | PASS | 95.6 |
| 0255 | canopus | ext4 | bios | off | file | empty | 80 | none | empty-password | PASS | 95.2 |
| 0256 | polaris | ext4 | uefi | off | file | short | 40 | none | install | PASS | 662.3 |
| 0257 | sol | btrfs | bios | on | none | special | 40 | none | install | PASS | 500.4 |
| 0258 | eliz | btrfs | uefi | on | zram | short | 20 | none | disk-too-small | PASS | 103.2 |
| 0259 | sol | ext4 | bios | off | file | empty | 40 | none | empty-password | PASS | 95.3 |
| 0260 | canopus | ext4 | uefi | off | zram | special | 40 | none | install | PASS | 584.1 |
| 0261 | sol | ext4 | uefi | off | file | long | 80 | none | install | PASS | 499.5 |
| 0262 | canopus | btrfs | uefi | off | file | long | 20 | none | disk-too-small | PASS | 102.9 |
| 0263 | capella | ext4 | uefi | on | file | special | 40 | none | install | PASS | 617.6 |
| 0264 | sol | ext4 | uefi | off | none | special | 80 | none | install | PASS | 496.5 |
| 0265 | sol | ext4 | uefi | on | none | long | 80 | none | install | PASS | 553.5 |
| 0266 | polaris | ext4 | uefi | off | zram | empty | 20 | none | empty-password | PASS | 95.2 |
| 0267 | canopus | btrfs | uefi | off | zram | short | 80 | none | install | PASS | 497.2 |
| 0268 | capella | btrfs | uefi | on | zram | empty | 20 | none | empty-password | PASS | 95.6 |
| 0269 | eliz | ext4 | bios | off | zram | special | 80 | none | install | PASS | 499.8 |
| 0270 | sirius | ext4 | bios | off | none | short | 80 | none | install | PASS | 553.1 |
| 0271 | eliz | ext4 | bios | on | none | short | 80 | none | install | PASS | 546.7 |
| 0272 | betelgeuse | btrfs | uefi | on | none | empty | 20 | ganymede | empty-password | PASS | 96.0 |
| 0273 | eliz | ext4 | bios | off | none | empty | 20 | none | empty-password | PASS | 95.3 |
| 0274 | sirius | ext4 | bios | off | none | short | 40 | none | install | PASS | 489.8 |
| 0275 | sirius | btrfs | bios | on | zram | short | 40 | none | install | PASS | 445.0 |
| 0276 | betelgeuse | ext4 | uefi | on | zram | special | 40 | luna | install | PASS | 642.9 |
| 0277 | sol | btrfs | bios | on | zram | short | 80 | none | install | PASS | 446.4 |
| 0278 | canopus | btrfs | bios | on | zram | long | 40 | none | install | PASS | 522.0 |
| 0279 | sirius | btrfs | uefi | off | none | empty | 40 | none | empty-password | PASS | 95.2 |
| 0280 | capella | ext4 | bios | on | file | empty | 80 | none | empty-password | PASS | 95.5 |
| 0281 | capella | btrfs | bios | on | zram | short | 20 | none | disk-too-small | PASS | 103.6 |
| 0282 | capella | btrfs | bios | on | file | empty | 40 | none | empty-password | PASS | 96.2 |
| 0283 | canopus | ext4 | bios | on | zram | empty | 80 | none | empty-password | PASS | 95.4 |
| 0284 | polaris | ext4 | uefi | on | zram | empty | 80 | none | empty-password | PASS | 95.5 |
| 0285 | eliz | ext4 | bios | on | zram | empty | 40 | none | empty-password | PASS | 95.6 |
| 0286 | capella | ext4 | uefi | off | none | special | 80 | none | install | PASS | 584.4 |
| 0287 | polaris | ext4 | bios | on | zram | empty | 40 | none | empty-password | PASS | 95.5 |
| 0288 | canopus | btrfs | bios | on | zram | special | 80 | none | install | PASS | 532.6 |
| 0289 | canopus | ext4 | bios | on | file | long | 20 | none | disk-too-small | PASS | 103.2 |
| 0290 | eliz | ext4 | bios | off | zram | empty | 40 | none | empty-password | PASS | 95.3 |
| 0291 | betelgeuse | btrfs | uefi | off | file | empty | 20 | luna,io,titan,europa,ganymede,triton,antares | empty-password | PASS | 95.2 |
| 0292 | eliz | btrfs | uefi | on | zram | long | 80 | none | install | PASS | 478.6 |
| 0293 | sirius | ext4 | bios | on | zram | empty | 20 | none | empty-password | PASS | 95.4 |
| 0294 | betelgeuse | btrfs | uefi | on | file | long | 20 | none | disk-too-small | PASS | 108.2 |
| 0295 | betelgeuse | btrfs | uefi | on | file | special | 80 | ganymede | install | PASS | 673.5 |
| 0296 | polaris | ext4 | bios | off | zram | long | 80 | none | install | PASS | 646.7 |
| 0297 | sol | ext4 | uefi | off | file | long | 40 | none | install | PASS | 642.1 |
| 0298 | sirius | btrfs | uefi | on | zram | long | 80 | none | install | PASS | 430.4 |
| 0299 | sol | btrfs | uefi | on | none | short | 40 | none | install | PASS | 426.7 |
| 0300 | capella | ext4 | uefi | on | zram | empty | 80 | none | empty-password | PASS | 95.8 |
| 0301 | betelgeuse | ext4 | uefi | off | none | long | 80 | luna,io,titan,europa,ganymede,triton,antares | install | PASS | 831.7 |
