# Localisation

Languages: English (source), Ukrainian (`uk`), Spanish (`es`, neutral Latin American), French (`fr`). German (`de`) exists for the tool messages only.
Shared glossary of the localisation work: the product terms **Sun** and **Moon** stay in English in every language; a restore point is the user-facing word.
The Spanish and French texts were written without a native review; the tool word lists of `es`, `fr` and `de` carry the line `# machine-translated, unreviewed`.

## Inventory (what a user sees) and state

| Area | Where | Size | uk | es | fr |
|---|---|---|---|---|---|
| README | `README.md`, `README.uk.md`, `README.es.md`, `README.fr.md` | 468 lines each | yes | yes | yes |
| First-aid guide | `docs/FIRST-AID.md`, `.uk.md`, `docs/es/`, `docs/fr/` | 1 page | yes | yes | yes |
| Editions | `docs/EDITIONS.md`, `docs/uk/`, `docs/es/`, `docs/fr/` | 1 page | yes | yes | yes |
| Tool messages (shell `loc`/`say`/`ok`/`bad`, Python `tr`) | `overlay/system/usr/share/sunshine/i18n/<lang>.tsv`, read by `ui.sh` and `i18n.py` | uk 1016, es 1016, fr 1016, de 561 texts | complete | complete | complete |
| Tools covered | 58 scripts in `overlay/system/usr/local/bin`, 54 in `profile/airootfs/usr/local/bin` (`sunshine-doctor`, `sunshine-update-run/-check/-gui`, `sunshine-repo`, `sunshine-fix`, `sunshine-welcome`, `sunshine-session-notice` ...) | every literal text is in the table (test) | | | |
| Starmap Sun texts (tagline, description, needs_network, features, Moons, options) | `pkgs/sunshine-starmap/flavors/i18n/<lang>.json`, read by `sunshine-flavor` and the Calamares star map | 11 Suns, 11 Moons, 4 options | complete | complete | complete |
| App catalogue (name, description) | `catalogue/i18n/<lang>.toml`, carried into the Calamares app data by `tools/catalogue.py app-data` | 61 apps | complete | complete | complete |
| Installer slideshow | `profile/airootfs/etc/calamares/branding/sunshine/i18n.js` used by `show.qml` | 9 texts | complete | complete | complete |
| Health report check texts (name, what it examines, why it matters; report labels) | `pkgs/sunshine-health/lib/sunshine_health/i18n/<lang>.json` (key: check id), loaded by `texts.py`, used by the text report; JSON output and the reasons/evidence stay English | 68 checks | complete | complete | complete |

## Mechanisms

- **Tool messages:** a word list `<lang>.tsv` (`English text<TAB>translation`, `\n` for a line break, a trailing `*` in the key means a prefix with a value). The language comes from `language=` in `tools.conf` (the Welcome button writes it) or the locale. A missing key shows the English text.
- **Starmap and catalogue:** data files next to the English source; a missing language, Sun, app or key falls back to the English text. The Calamares modules (`StarMap.cpp`, `AppsPage.cpp`) choose by `QLocale().name()`.
- **Slideshow:** `I18n.L(english, Qt.locale().name)`; unknown text or language returns the English text.

## Tests
- `pkgs/sunshine-health/tests/test_i18n.py`: every check id has name/what/why in uk, es, fr with its paths, commands and options intact; a missing language, file or check falls back to English.

`python3 -m unittest -q test.test_i18n test.test_i18n_coverage test.test_catalogue_i18n test.test_slideshow_i18n` and `pkgs/sunshine-starmap/tests/test_i18n.py`: every text used by the tools exists in uk, es and fr; commands, paths, options and `%s` placeholders survive; Sun, catalogue and slideshow texts are complete and fall back to English for missing keys.

## Not translated

- The Qt `tr()` strings of the Calamares C++ pages (swap, database password, app page chrome, Starmap chrome: about 113 call sites): they need Qt `.ts` catalogues loaded by the Calamares build, which this repository does not have yet.
- Messages of the Calamares Python modules (a few progress lines), Calamares' own pages (Calamares ships its own translations).
- Dynamic messages built at run time from variables (only literal texts are checked by the coverage test).
- `docs/MANIFESTO.md`, `docs/ARCHITECTURE.md`, release notes, `RELEASING.md`, `research/`, `logs/`, `BUILDING_MATERIALS/`, `TODO/`: maintainer documents, kept in English.
- German tool word list: 561 texts, the newer 455 are missing (they show in English).
