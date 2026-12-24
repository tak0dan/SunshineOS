[English](RELEASE-POLICY.md) · [Українська](#українська) · [Español](#español) · [Français](#français)

# Release cadence and update-stream policy

Status: policy from 2026-12-23. "Today" means checked in this repository; "planned" means not built. The mechanics of publishing are in [RELEASING.md](RELEASING.md).

## Cadence (a commitment, not yet a record)

- A **dated ISO every one to two months**, named `SunshineOS_<version>_<Release|Beta|Testing>_<date>.iso`. If a month has nothing worth shipping (no installer, security or hardware fix), the next image is the two-month one; an image is never published untested to keep the date.
- Between ISOs, installed systems get fixes through the `[sunshine]` repository and `sunshine-update`; a new ISO exists for new installs. Nobody has to reinstall.
- The first published image under this policy sets the first date; the schedule is then kept on the project's release page. Until then there is **no record of regular releases**: do not read the cadence as a track record.

## Changelog for every release

- Each image has release notes written by `tools/release-notes.py` (per compression profile): what was tested (VM only, unless the notes say otherwise), the Secure Boot status, and the stability label of every sun, read from `pkgs/sunshine-starmap/flavors/*.json`.
- Human-written notes for notable releases live in `docs/RELEASE-NOTES-*.md`.
- Installed systems read the project news with `sunshine-news` (Sunshine items and Arch Linux news); `sunshine-update` points to it before it changes anything and stops on an Arch "manual intervention" notice.

## What "stable" and "preview" mean

| Label | Meaning | Today |
|---|---|---|
| **stable** | Installs and boots in the VM matrix on BIOS and UEFI, updates cleanly, has a test for each tool it ships, no known data-loss defect | Sol, Priorus |
| **preview** (flavor labels `beta` and `alpha`) | Works in parts; may fail to install or update; not for a machine you cannot reinstall | every other sun |
| **Release / Beta / Testing** (ISO channel in the file name) | Release is what the download button serves; Beta and Testing are for testers | Release; Alpha compression profile is Testing |

A sun moves from preview to stable only with an install test on file. "Stable" never means tested on real hardware: the README's Known limits say where that stands.

## Update channels

| Channel | Today | Planned |
|---|---|---|
| `[sunshine]` repository, signed channel **`repo-2026d`** (key 2026-D); tools channel **`tools-2026d`** | Yes. One rolling repository; everything published is available to all installed systems. Older `repo-2026c` systems migrate with the recover script (README) | none |
| Arch repositories (core, extra, multilib) and optional ones through `sunshine-repo` / `sunshine-repos` | Yes, rolling, as Arch publishes them. `sunshine-update` makes a restore point first on btrfs, handles `.pacnew`, supports hold-back and downgrade | none |
| **Testing path** for `[sunshine]` (packages wait there before the main repository) | **No.** There is no staging repository | Publish to a `testing` path first and promote after a fixed number of days (gap 14 in `TODO/tasks/19-competitive-gaps.md`). Until then the safety is restore points, hold-back, dated news and the pacman guard |
| Delayed Arch snapshots (Manjaro-style "stable branch") | **No** | Not planned: Sunshine follows Arch, and says so |
| ISO channels | Standard, Compact, Performance, Alpha compression profiles of one build | none |

## Security fixes

A security fix is published to `[sunshine]` as soon as it is built and tested, and noted in the news; it does not wait for the next ISO. See [SECURITY.md](../SECURITY.md).

## Українська
Новий ISO з датою кожні один-два місяці; між ними виправлення надходять через репозиторій `[sunshine]` і `sunshine-update`. Для кожного образу є примітки до випуску (`tools/release-notes.py`), новини — `sunshine-news`. «Stable» зараз лише Sol і Priorus, решта — «preview». Канали: `repo-2026d` і `tools-2026d` існують; тестового шляху (testing) і відкладених знімків Arch немає — це лише план. Регулярних випусків поки що немає в історії.

## Español
Una ISO fechada cada uno o dos meses; entre ellas, las correcciones llegan por el repositorio `[sunshine]` y `sunshine-update`. Cada imagen tiene notas de versión (`tools/release-notes.py`); las novedades, con `sunshine-news`. Hoy solo Sol y Priorus son «stable»; el resto es «preview». Canales: existen `repo-2026d` y `tools-2026d`; la ruta de pruebas (testing) y las instantáneas retrasadas de Arch no existen (solo planificadas). Aún no hay historial de lanzamientos regulares.

## Français
Une ISO datée tous les un à deux mois ; entre-temps, les correctifs arrivent par le dépôt `[sunshine]` et `sunshine-update`. Chaque image a ses notes de version (`tools/release-notes.py`) ; les nouvelles : `sunshine-news`. Aujourd'hui seuls Sol et Priorus sont « stable », les autres « preview ». Canaux : `repo-2026d` et `tools-2026d` existent ; le chemin de test (testing) et les instantanés Arch différés n'existent pas (prévus seulement). Il n'y a pas encore d'historique de versions régulières.
