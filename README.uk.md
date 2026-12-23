🌐 **[tak0dan.github.io/sunshineos-site/uk](https://tak0dan.github.io/sunshineos-site/uk/)** &nbsp;·&nbsp; [English](README.md) &nbsp;·&nbsp; Українська

<div align="center">

<img src="docs/img/logo.png" width="128" alt="Логотип Sunshine OS">

# Sunshine OS

**Красиве середовище. Система, створена для роботи.**

*Красива назовні. Продумана всередині.*

<a href="https://tak0dan.github.io/sunshineos-site/uk/?download=1#install"><img src="docs/img/btn-download-uk.svg" alt="Завантажити Sunshine OS" height="56"></a>&nbsp;&nbsp;<a href="https://tak0dan.github.io/sunshineos-site/uk/"><img src="docs/img/btn-site-uk.svg" alt="Відкрити сайт" height="56"></a>

<sub>Кнопка завантаження просить сайт розпочати завантаження: файл збереже ваш браузер, а ви залишитеся на сторінці.</sub>

<br>

![Arch Linux](https://img.shields.io/badge/основа-Arch%20Linux-ffb12e?style=flat-square&labelColor=151024)
![x86_64](https://img.shields.io/badge/архітектура-x86__64-ff8a3a?style=flat-square&labelColor=151024)
![UEFI + BIOS](https://img.shields.io/badge/завантаження-UEFI%20%2B%20BIOS-d9531e?style=flat-square&labelColor=151024)
![Hyprland](https://img.shields.io/badge/середовище-Hyprland%20%2B%20Plasma-ffd25c?style=flat-square&labelColor=151024)
![btrfs](https://img.shields.io/badge/знімки-btrfs%20%2B%20snapper-ffb12e?style=flat-square&labelColor=151024)
[![Випуск](https://img.shields.io/github/v/release/tak0dan/SunshineOS?filter=v13*&style=flat-square&labelColor=151024&color=ff8a3a)](https://github.com/tak0dan/SunshineOS/releases)

<img src="docs/img/palette.svg" width="720" alt="">

</div>

![Головна сторінка Sunshine OS](docs/screenshots/hero.png)

<p align="center">
<a href="#що-це">Що це</a> ·
<a href="#встановлення">Встановлення</a> ·
<a href="#що-всередині">Що всередині</a> ·
<a href="#як-працює-інсталятор">Інсталятор</a> ·
<a href="#інструменти-sunshine">Інструменти</a> ·
<a href="#що-робити-якщо-щось-зламалося">Якщо зламалося</a> ·
<a href="#зберіть-самі">Збірка</a> ·
<a href="#публікація">Публікація</a> ·
<a href="#структура-репозиторію">Структура</a> ·
<a href="#stay-with-ukraine-залишайтеся-з-україною">Україна</a>
</p>

---

## Що це

Sunshine OS поєднує свободу й свіжість Arch Linux із зручністю ретельно налаштованого середовища. Найновіші пакети, єдиний магазин програм, інтуїтивне середовище Hyprland і повний набір засобів для обслуговування та відновлення системи. Від графічного керування програмами до знімків Btrfs і спеціальних утиліт ремонту — усе створене для того, щоб щоденна робота за комп’ютером була приємною та надійною.

Це **самостійний дистрибутив на основі Arch**, а не перезбірка чужого ISO: живий образ — це профіль [archiso](https://wiki.archlinux.org/title/Archiso) у цьому репозиторії, який збирається всередині контейнера, тож збірка ніколи не зачіпає вашу систему, а встановлюється він через [Calamares](https://calamares.io/). Усередині — звичайний Arch, тож `pacman`, AUR та Arch Wiki повністю застосовні.

> **Красива назовні. Продумана всередині.**

![Вступ](docs/screenshots/intro.png)

## Встановлення

Запишіть ISO на флешку й завантажтеся з неї. Нічого на вашому комп’ютері не зміниться, доки ви не натиснете **Install**.

1. **Завантажте ISO** кнопкою вище або зі [сторінки випусків](https://github.com/tak0dan/SunshineOS/releases) (найновіший запис `Sunshine OS`; там є й випуски теми). Поточний стандартний випуск — 13.4.8.1.17 (Zstd 15). Компактний (Zstd 22) і Швидкий (Zstd 11) — альтернативи; Alpha (Zstd 1) призначений для тестування. Частини ISO можна зібрати й перевірити SHA-256 вбудованим завантажувачем на сайті.
2. **Перевірте його** (необов’язково, але бажано): порівняйте SHA-256 на сайті або з файлом `.sha256` випуску.
3. **Запишіть на флешку.** Підійде будь-яка програма. У Linux — за допомогою `dd`:
   ```sh
   cd ~/Downloads
   sudo dd if=SunshineOS_<версія>_Release_<дата>.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
4. **Завантажтеся з неї** (UEFI або застарілий BIOS). Живий сеанс запускається в KDE Plasma, і саме відкривається вікно **Welcome**.
5. **Оберіть «Install Sunshine OS»** (40 ГБ — практичний початковий обсяг; окремим Сонцям і Місяцям може знадобитися більше), виберіть **btrfs**, щоб мати точки відновлення, і за бажання позначте шифрування всієї системи. Не вимикайте мережу: середовище Hyprland встановлюється окремим кроком.

Після встановлення оберіть **«Відновити вигляд»** у Sunshine Welcome, щоб застосувати актуальну тему й налаштування стільниці, або виконайте `sunshine-restore-visuals`. Команда працює офлайн і застосовує вже встановлені файли.

![Розділ встановлення на сайті](docs/screenshots/install.png)

| | |
| --- | --- |
| Режими завантаження | UEFI (GRUB) і застарілий BIOS (syslinux) |
| Файлові системи | btrfs (зі знімками) або ext4 |
| Шифрування | LUKS, одна парольна фраза, яку запитує GRUB |
| Інсталятори | Calamares (графічний) і текстовий |

Якщо знайдено вже встановлену Sunshine OS, графічний інсталятор додає сторінку **оновлення** (`sunshine-upgrade`).

### Чого чекати від цього випуску

**Розмір завантаження.** Опубліковані образи 13.4.8.1.17: 4,71 ГБ (Стандартний, Zstd 15), 4,44 ГБ (Компактний, Zstd 22), 4,73 ГБ (Швидкий, Zstd 11) і 5,36 ГБ (Alpha, Zstd 1); флешки на 8 ГБ достатньо. У наступній збірці на образі вже немає COSMIC, GNOME, компіляторів і yt-dlp (виміряно на розпакованому образі від 22.12.2026: файлова система Zstd 15 зменшується з 4,56 до 3,64 ГБ, тож Стандартний ISO має вийти близько 3,8 ГБ — завантажувальні файли додають ≈0,15 ГБ; справжні розміри буде вказано разом із наступним ISO). Якщо обрати COSMIC або GNOME, їх буде завантажено під час встановлення; якщо завантаження неможливе, як запасна лишається Plasma.

**Secure Boot поки що не підтримується.** Завантажувальні файли не підписані. Перед встановленням вимкніть Secure Boot у налаштуваннях прошивки, інакше встановлена система не запуститься. `sunshine-secureboot status` лише показує стан і нічого не змінює.

**Готовність Сонць.** Позначка — та, що на зоряній мапі. Доказ — те, що справді запускали, лише у віртуальних машинах (без реального заліза):

| Сонце | Позначка | Що запускали |
| --- | --- | --- |
| Sol | stable | текстовий інсталятор: 27 встановлень і 17 очікуваних відмов пройшли на образі від 16.12.2026; розбір Calamares щоразу знаходив середні дефекти; один випадок новішої матриці, яка ще й завантажує встановлену систему, пройшов (UEFI, btrfs, шифрування) |
| Betelgeuse, Capella, Polaris, Canopus, Eliz | beta | текстовий інсталятор: по 15–22 встановлення пройшли на образі від 16.12.2026 (встановлені системи в тій матриці не запускали); Betelgeuse з усіма сімома місяцями також один раз завантажилась у режимі BIOS |
| Sirius | alpha | пройшло 17 встановлень текстовим інсталятором; один випадок новішої матриці з завантаженням встановленої системи (BIOS, btrfs) |
| Eirwen | beta | у матриці немає; ВМ: встановлення, BIOS+UEFI на одному диску, перебудова і відкат пройдені (research/510); GUI Calamares не перевірено |
| Priorus | stable, лише онлайн | встановлення Calamares на базі Arch пройшло у ВМ (UEFI, ext4; образ 2026-12-23), далі `-S` програм на Python/Meson і autotools (irssi, lynx), `-R`, `-Syu` і `sunshine-portage check` — без помилок, `pacman -Qkk` без змін; btrfs і шифрування не перевірялися, а дерево Gentoo новіше за інструменти Arch, тож окремі пакунки можуть не збиратися (тоді система не змінюється) |
| Midra | beta, ще не обирається | інсталятор написано; стане доступною лише після проходження тесту встановлення |

Новіша матриця (текстовий інсталятор, потім запуск встановленої системи) налічує 222 заплановані випадки; на момент написання пройшло два, а повної матриці з клацанням у Calamares ще немає. Усе, крім Sol, вважайте тестовим програмним забезпеченням.

Sunshine OS працює лише на systemd; [чому](docs/SYSTEMD-ONLY.md).

**Автоматичне встановлення з терміналу.** `sunshine-install` приймає `SUNSHINE_AUTO=1`, `SUNSHINE_DISK`, `SUNSHINE_USER` і `SUNSHINE_PASS_FILE` (файл, перший рядок якого є паролем); з `SUNSHINE_ENCRYPT=yes` — ще `SUNSHINE_LUKS_PASS_FILE`. Паролі не читаються зі значень змінних середовища чи аргументів. Підкачка на диску: `SUNSHINE_SWAP=swap` (типово) `|hibernate|none` і `SUNSHINE_SWAP_SIZE=ram` (типово) `|2xram`; якщо вона не вміщається, встановлювач зупиняється до стирання диска.

Текстовий інсталятор також приймає `SUNSHINE_FLAVOR` і `SUNSHINE_MOONS` зі списком через кому; його меню пропонує всі доступні для встановлення Сонця. Поточний випуск — 13.4.8.1.17. Серед попередніх виправлень Calamares: видалення невибраних стільниць, повтор після невдалої спроби та відновлений фінальний крок. Сторінки інсталятора прокручуються, щоб кнопка **Install** залишалася доступною на малих екранах. На сторінці підсумку показано розділи EFI, системи й підкачки, а також пояснено, коли в режимі BIOS розділу EFI немає.

Профілі поточного випуску, файли ISO та контрольні суми наведені на [сторінці завантаження SunshineOS](https://tak0dan.github.io/sunshineos-site/).

## Sunshine OS у WSL

> **Стан: на Windows не перевірено.** Перевірено лише `test/wsl-static.sh` (синтаксис і пробний запуск). Збирач ще не читає налаштування каналів 2026 року, тож повна збірка, найімовірніше, зупиниться на репозиторії `[sunshine]`.

`./sunshineos-wsl-build.sh --dry-run` показує план; без параметра створюється `out/sunshineos.rootfs.tar.zst` для `wsl --import`. Подробиці — в [англійському README](README.md#sunshine-os-in-wsl).

## Що всередині

![Що входить](docs/screenshots/features.png)

### Коротко

| Рівень | Що постачається в Sunshine OS |
| --- | --- |
| Основа | Arch Linux, неперервні випуски; офіційні репозиторії, а поверх — AUR і Flathub |
| Ядро | Arch `linux`, `linux-firmware`, `sof-firmware`, мікрокод AMD та Intel |
| Ініціалізація | systemd |
| Завантаження | GRUB на UEFI та BIOS; живий носій — через GRUB (UEFI) або syslinux (BIOS) |
| Файлові системи | btrfs із `snapper`, `snap-pac`, `grub-btrfs`, `btrfs-assistant`; або ext4 |
| Шифрування | `cryptsetup` / LUKS; файл ключа кладеться в initramfs, тож GRUB питає лише один раз |
| Середовище | KDE Plasma в живому сеансі; Hyprland + Quickshell (`uwsm`, `hypridle`, `hyprlock`) на встановленій системі; SDDM |
| Графіка | Wayland, Xwayland, Mesa |
| Звук | PipeWire (сумісний з ALSA, PulseAudio та JACK), WirePlumber |
| Мережа | NetworkManager, iwd, BlueZ, `ufw` |
| Живлення та пам’ять | `power-profiles-daemon`, `zram-generator` |
| Оболонка | fish із запрошенням starship, термінал `foot`, доступний zsh; `btop`, `eza`, `ripgrep` |
| Пакети | `pacman`, `paru`, Flatpak, а Sunshine Store — єдиний інтерфейс |
| Теми | `matugen` виводить колірну схему зі шпалер і застосовує її в оболонці, терміналі та програмах |
| Додатково | KDE Connect, Sunshine pet і toolbox. Немає на ISO: підтримка AirPods (плитка AirPods у Welcome пропонує встановити `librepods`) |

### Цифри

| | |
| --- | --- |
| Пакетів у живому образі | 312 у списку `profile/packages.x86_64` (Sol не бере `nix`) |
| Пакетів у корисному навантаженні Hyprland | 114 (`hyprland/packages.txt`), постачаються як офлайн-репозиторій |
| Команд і допоміжних скриптів Sunshine | 58 скриптів `sunshine-*` у `profile/airootfs/usr/local/bin`, плюс інструменти в окремих пакетах |
| Рецепти локальних пакетів | 20 `PKGBUILD` у `pkgs/` |
| Образ | SquashFS; типово `xz`, зі змінною `ZSTD_LEVEL` — `zstd` (випуски: 15) |

### Вигляд

Тепла темна палітра за замовчуванням: золото на глибокому індиго, п’ять тем (Світанок, Полудень, Жар, Присмерк, Північ), спільних для середовища та сайту.

![Теми](docs/screenshots/themes.png)

Глобальна тема Plasma містить актуальну заставку Sunshine з анімацією дев’яти променів.

![Попередній перегляд заставки Sunshine OS у Plasma](docs/previews/sunshine-theme/splash.png)

## Як працює інсталятор

Інсталятор — це Calamares із власними модулями Sunshine. `sunshine-install` копіює живу систему на диск без підключення до мережі; решту роблять кроки `shellprocess`, описані в `profile/airootfs/etc/calamares/`.

```mermaid
flowchart LR
  A[welcome · locale · keyboard] --> B[partition]
  B --> C[users · netinstall · star map · database password · summary]
  C --> D[mount · unpackfs · machineid · fstab · luksbootkeyfile]
  D --> E[locale · keyboard · localecfg · location · cleanup]
  E --> F[sunshineapps · hyprland]
  F --> G[netup · packages · netdown · ownbase · flavor]
  G --> H[users · usershell · crypt · snapshots · sources]
  H --> I[networkcfg · hwclock · services-systemd]
  I --> J[initcpio · grubcfg · bootloader]
  J --> K[umount · finished]
```

| Крок | Що робить |
| --- | --- |
| `shellprocess@cleanup` | `sunshine-post-install` прибирає налаштування живого сеансу з цільової системи (виконується в chroot, до створення користувача) |
| `shellprocess@hyprland` | `sunshine-hyprland-install` працює із живої системи (не в chroot): встановлює в ціль навантаження Hyprland — dotfiles, офлайн-репозиторій пакетів і Python venv |
| `shellprocess@usershell` | `sunshine-set-shell` робить fish оболонкою входу нового користувача |
| `shellprocess@crypt` | `sunshine-crypt-setup` кладе `/crypto_keyfile.bin` від Calamares в initramfs, щоб парольну фразу запитував лише GRUB, один раз |
| `shellprocess@snapshots` | `sunshine-snapshots-setup` створює конфігурацію snapper для `/`, таймери знімків і очищення та перший знімок |

Інсталятор також переносить вибрані застосунки (`sunshineapps`), встановлює вибрані пакети, позичаючи мережу живої системи (`netup`, `packages`, `netdown`), реєструє пакет `sunshine-base` (`ownbase`), налаштовує вибране на зоряній карті (`flavor`) і переносить попередньо встановлені пакети до їхніх джерел (`sources`; без мережі — під час першого оновлення). Якщо позначено базу даних, окрема сторінка питає пароль і зберігає лише хеш.

## Видання, репозиторії та стільниця Plasma

- **Сонця й місяці.** Зоряна мапа інсталятора («Оберіть своє Сонце») пропонує збірки: **Sol** (основна), **Sirius** (декларативна: Nix, `sunshine-declare`), **Betelgeuse** (база в стилі SteamOS у вигляді Sunshine: `/usr` лише для читання, відкат до знімків, скидання до заводських налаштувань, сеанс Steam Console), **Capella** (потужне середовище розробки: `sunshine-dev`), **Polaris** (XFCE з посиленою приватністю: суворий брандмауер, трафік через Tor, мости й лабораторний режим) та **Canopus** (для тих, хто будує Sunshine OS: `sunshine-hack`), **Eirwen** (NixOS як основна система зі звичайним `configuration.nix` та каналом nixpkgs, без flakes за замовчуванням) і **Eliz(Y3l4Z-4V3T4)** (найзручніше Сонце для щоденного використання з підказками, ремонтом, точками відновлення та відкатом). **Midra** — вимкнена майбутня зоря Gentoo Stage 3 з командами у стилі pacman для Portage. У Сонця можуть бути **місяці**: позначки поруч з описом. У Betelgeuse це Luna (робота), Io (ігри), Titan (розробка), Europa (створення контенту), Ganymede (навчання), Triton (медіацентр) і Antares (домашня лабораторія та хмара); можна обирати будь-яку комбінацію. Усі випущені Сонця обираються на зоряній мапі спільного ISO; для Eirwen потрібен графічний Calamares, щоб встановити NixOS. Sirius та Eirwen завантажують Nix лише після вибору, а Eirwen отримує шпалери з опублікованого репозиторію. Betelgeuse з усіма сімома місяцями встановили в BIOS-режимі у віртуальній машині й завантажили. Збірки описані JSON-файлами в `pkgs/sunshine-starmap/flavors/` і застосовуються командою `sunshine-flavor apply SUN --moons a,b`; Arch-based Сонця й місяці мають невеликі пакунки лише для Sunshine (`sunshine-edition-*`, `sunshine-moon-*`); Eirwen встановлює NixOS зі звичайної конфігурації `configuration.nix` та каналу nixpkgs; flakes вимкнені типово. Див. `docs/EDITIONS.md`. Офіційний випуск — спільний ISO із зоряною мапою, а не окремий ISO для кожного Сонця. `SUNSHINE_EDITION` призначений лише для ізольованих тестів розробки. Кожне випущене Сонце має прозорий PNG-логотип (доступний через `fastfetch --logo <сонце>`; `--logo SunshineOS` показує ASCII-логотип інсталятора) і п'ять шпалер. Arch-Сонця використовують пакунок `sunshine-art-<сонце>`; Eirwen отримує закріплену версію ресурсів із [sunshineos-wallpapers](https://github.com/tak0dan/sunshineos-wallpapers) після вибору. Джерело оформлення зберігається в цьому репозиторії. Стаття про Сонця є на сайті. У Canopus є робочий простір збірки: `components.toml` перелічує замінні частини (дерева overlay, каталог програм, `sunshine-base`, `sunshine-update`, `sunshine-store`, Calamares ...), `sunshine-hack component swap` замінює одну локально, а `sunshine-hack vm` завантажує розпаковану файлову систему в QEMU замість ISO (див. `docs/CANOPUS.md`).
- **Репозиторії.** Спочатку upstream: пакунок, що існує в upstream, зберігає його назву; назви `sunshine-*` лише для інструментів Sunshine. `core`, `extra`, `multilib`, `chaotic-aur` і `[sunshine]` завжди ввімкнені в такому порядку: решта репозиторіїв (Garuda, Athena OS, власні) стоять **після** `[sunshine]` у своєму відносному порядку, тож жоден з них не затіняє офіційний пакунок; відсутній репозиторій пропускається, а не додається (оптимізовані репозиторії CachyOS, які навмисно замінюють Arch, лишаються нагорі). `sunshine-repo` тримає цей порядок (одна реалізація, `repo_order.py`: `sunshine-repo order check|fix`); оновлення, `sunshine-doctor`, перевірка здоров'я, інсталятор і конвертер спершу виправляють хибний порядок і повідомляють про це. `sunshine-repos` за запитом додає необов'язкові репозиторії (CachyOS, Athena OS, Garuda Linux, SteamOS) із закріпленими ключами підпису та відкатом, якщо синхронізація бази не вдалася. `sunshine-update` ранжує дзеркала через `rate-mirrors`.
- **Вхідні дані збірки.** `sunshine-base` і `sunshine-update` — пакунки цього репозиторію (`pkgs/sunshine-base`, `pkgs/sunshine-update`): `tools/stage-base.sh` готує їхні джерела з робочої копії, а звичайна збірка пакунків робить їх разом з усіма іншими в `repo/` (репозиторій `[sunshine]`). Скрипти конвертера, які вони містять (`sunshine-converge` та інші), беруться з репозиторію `sunshineos-repo`: `SUNSHINE_REPO_SRC` (типово `../sunshineos-repo`, інакше клонується в `cache/`). `overlay/system` — єдине джерело спільних інструментів: `tools/sync-overlay.sh` копіює його в `profile/airootfs/` (збірка робить це сама; запустіть його перед тестами, що читають профіль).
- **Стільниця.** Меню «Пуск» — стандартна програма запуску застосунків KDE. Сеанс Plasma використовує тему Sunshine Plasma 4.1.6, віджет оновлень на панелі завдань, рамку вікна та стиль Kvantum; на встановлених системах зміни застосовуються під час наступного входу. Ресурси публікує в [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) `tools/publish-assets.sh`.
- **Канали підпису (2026).** Нові встановлення використовують `repo-2026d` і `tools-2026d`, підписані ключем 2026-D (`D529E172B85954614BE625CDA74372511A583EBA`). Його набір ключів відкликає 2026-C (`3C3DAF1291CF343D16E2C11C606C659613D69B87`). Канал `repo-2026c` залишається без змін; наявним системам потрібен окремо довірений перехід, оскільки пароль 2026-C недоступний.
- **Дизайн.** Кольори, шрифти, відступи, радіуси, тіні та рух у нових застосунках виводяться з формул (поворот відтінку в OKLCH, модульна шкала, вкладений радіус = зовнішній радіус − відступ − рамка), а не підбираються вручну.
- **Інтерфейс інструментів.** Усі shell-інструменти використовують `usr/local/lib/sunshine/ui.sh` (привітні повідомлення, ASCII-графік під час роботи, сонце з символів Брайля після успіху, український словник `uk.tsv`); налаштування — `/etc/sunshine/tools.conf`.

## Інструменти Sunshine

![Системні інструменти](docs/screenshots/tools.png)

| Команда | Призначення |
| --- | --- |
| `sunshine-upgrade` | Оновлює встановлену Sunshine OS із живої системи, зберігаючи `/home`, вибрані пакети та користувачів |
| `sunshine-preflight`, `sunshine-mirrors`, `sunshine-pacman-guard` | Перевірки перед оновленням, ранжування дзеркал із резервними копіями, запобіжники навколо транзакцій pacman |
| `sunshine-handoff`, `sunshine-evolution` | Перенесення компонентів до їхніх справжніх джерел; міграція системи на основі Arch до поточної Sunshine OS |
| `sunshine-toolbox`, `sunshine-unison` | Черга інструментів обслуговування; один набір налаштувань для кількох середовищ |
| `sunshine-doctor` | Перевірка ідентичності, менеджера пакетів, середовища, файлів завантаження, служб і точок відновлення. `--fix` виправляє те, що безпечно виправляти, і ніколи не видаляє ваших пакетів чи файлів; `--quiet` показує лише проблеми |
| `sunshine-health` | `--check` нічого не змінює; `--fix` виправляє проблеми, доки їх не залишиться, і повертає ненульовий код зі списком, якщо щось залишилося; `--transform` перетворює систему на основі Arch на Sunshine OS (поки перевірено лише в контейнерах). Допоміжні пакунки: `sunshine-dkms-rebuild`, `sunshine-boot-rebuild`, `sunshine-snapper-tools`; похідний від garuda-health 1.12.0, GPL-3.0-or-later |
| `suspcheck` | Перевіряє пакунки AUR до збирання; інтегрується з paru (`PreBuildCommand`) і yay. Джерела: URLhaus, HaGeZi, Phishing.Database, список викрадених пакунків Arch і санкційні списки; попереджає перед ризикованим збиранням і блокує найнебезпечніше. Версія 2.0.0; репозиторій `tak0dan/suspcheck` |
| `sunshine-rescue` | З живого сеансу: знаходить встановлену систему (LUKS, btrfs `@`, ext4, XFS), монтує її так, як fstab, і лагодить базу пакетів, ядро, initramfs, GRUB, fstab; скидання пароля, fsck, chroot |
| `sunshine-toolsync` | Отримує найновіші інструменти з [sunshine-tools](https://github.com/tak0dan/sunshine-tools) (підписаний маніфест, SHA-256 для кожного файлу, відкат); `sunshine-update` запускає його першим |
| `sunshine-kernel` | Декілька ядр одночасно (linux, lts, zen, hardened, CachyOS ...): встановлення, видалення, типовий пункт завантаження |
| `sunshine-performance` | Один перемикач для zram, sysctl, планувальників вводу/виводу, earlyoom, ananicy, TRIM, обмежень журналу; `bench` показує числа |
| `sunshine-gaming` | Графічний стек для виявленої GPU, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope та налаштування продуктивності |
| `sunshine-drivers` | Виявляє обладнання й встановлює драйвери: NVIDIA (відкриті модулі, DKMS для кожного ядра, налаштування Wayland, PRIME), Wi-Fi Broadcom, допоміжні програми для ноутбуків, інструменти для гостьових систем |
| `sunshine-desktops` | Встановлює GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm чи Awesome поруч із Plasma |
| `sunshine-snapshot` | Точки відновлення з одним механізмом на систему (snapper на btrfs, timeshift на ext4 та інших): перегляд, створення, видалення, відновлення |
| `sunshine-boot-repair` | Перебудовує initramfs, перевіряє образ ядра, відновлює GRUB і його меню на встановленій системі |
| `sunshine-fix-pacman` | Прибирає застарілі блокування, лагодить в’язку ключів, оновлює застарілі дзеркала, відбудовує пошкоджені бази |
| `sunshine-cleanup` | Звільняє місце: старі файли пакетів, невикористані пакети (спитає), старі журнали, старі точки відновлення |
| `sunshine-update` | Графічна точка входу для повного оновлення: системи, AUR, Flatpak, міграцій і перевірки стану |
| `sunshine-update-notifier` | Таймер користувача, що повідомляє про доступні оновлення |
| `sunshine-identity` | Залишає `os-release`, `lsb-release`, `issue` і `motd` як Sunshine OS; хук pacman запускає його після кожного оновлення `filesystem` |
| `sunshine-info` | Відомості про систему, які можна вставити у звернення по допомогу |
| `sunshine-prompt` | Перемикає стиль запрошення терміналу (`tokyo` або `pastel`) |
| `sunshine-term`, `sunshine-session` | Термінал зі стартовою анімацією Sunshine, потім fastfetch, потім ваша оболонка |
| `sunshine-session-notice` | Якщо Hyprland не може запуститися (наприклад, у VirtualBox), замість нього стартує Plasma, і вас про це повідомляють |

### Точки відновлення

`snapper` робить регулярні знімки, `snap-pac` обрамляє кожне оновлення пакетів знімками *до* і *після*, а `grub-btrfs` показує їх як завантажувані пункти в меню GRUB. Щось зламалося? Перезавантажтеся, оберіть «Sunshine OS snapshots» у меню завантаження, а потім відновіть через Btrfs Assistant.

### Захист ідентичності

Звичайне оновлення пакета `filesystem` в Arch повернуло б системі назву «Arch Linux». Хук pacman `sunshine-identity` повертає ідентичність Sunshine OS, тож `fastfetch`, `os-release` та екран входу залишаються правильними.

### Sunshine Store

Одна програма для pacman, AUR і Flatpak. Встановлені пакети позначені, а джерела розрізняються кольором. Код: [tak0dan/sunshine-store](https://github.com/tak0dan/sunshine-store).

## Що робити, якщо щось зламалося

Усі наведені нижче команди існують у Sunshine OS і були перевірені у віртуальній машині. Починайте з першого рядка й зупиніться, коли проблему усунено.

| Ситуація | Що робити |
| --- | --- |
| **Комп’ютер не вмикається** (чорний екран, помилка GRUB, «no initramfs») | Завантажтеся з флешки Sunshine OS, оберіть «живий сеанс». Відкрийте вікно Welcome й натисніть **Відремонтувати встановлену систему** (або виконайте `sudo sunshine-rescue repair`). Він знайде вашу систему, перевірить диск, відбудує файли ядра та меню завантаження й збереже журнал у `/var/log/sunshine/` на вашій системі. Перезавантажтеся без флешки. |
| **Чорний екран одразу після логотипу** | У меню завантаження оберіть **безпечну графіку (nomodeset)**. Потім виконайте `sudo sunshine-drivers detect`; власники NVIDIA: `sudo sunshine-drivers install`. |
| **Забув пароль** | У живому сеансі: `sudo sunshine-rescue passwd YOURNAME`. |
| **Оновлення щось зламало** | У меню завантаження оберіть точку відновлення (системи з btrfs) або виконайте `sunshine-snapshot list` і відновіться. Потім `sudo sunshine-doctor --fix`. |
| **Оновлення зупиняється з помилками ключів чи бази даних** | `sudo sunshine-fix-pacman`, потім знову `sunshine-update`. |
| **Вигляд середовища змінився** (немає значків, панелі, кольори не ті) | `sunshine-reset-plasma` (спочатку ваші налаштування зберігаються; `--undo` повертає їх). |
| **Немає звуку / немає мережі / немає зображення на другому моніторі / повільна графіка / диск заповнений** | `sunshine-fix audio`, `sunshine-fix network`, `sunshine-fix display`, `sunshine-fix gpu`, `sunshine-fix storage` (або `sunshine-fix all`). |
| **Я не знаю, що зламалося** | `sudo sunshine-doctor` (перевірка без змін) і `sunshine-support` (створить звіт без ваших особистих даних, щоб надіслати тому, хто допомагає). |
| **Завантажується не те ядро / я хочу інше ядро** | `sudo sunshine-kernel list`, `sudo sunshine-kernel install linux-lts`, `sudo sunshine-kernel default linux-lts`. |
| **Ігри працюють погано** | `sudo sunshine-gaming install`, `sudo sunshine-performance on`; у параметрах запуску Steam: `sunshine-game-run %command%`. |
| **Я хочу інше середовище** | `sudo sunshine-desktops list`, `sudo sunshine-desktops install gnome`; оберіть його на екрані входу. |
| **Я хочу захистити свої файли** | `sunshine-backup init /path/to/backup-folder`, потім `sunshine-backup run`; `sunshine-backup schedule on` — для щоденної копії. |

### Добре знати

- `sudo sunshine-doctor --fix` спочатку створює точку відновлення (btrfs), виправляє лише те, що безпечно, і ніколи не видаляє ваші файли.
- Інструменти оновлюються самі: `sunshine-update` спочатку завантажує найновіші підписані інструменти. `sudo sunshine-toolsync status` показує версію, а `rollback` скасовує останнє оновлення інструментів.
- Файрвол увімкнено (вхідні з’єднання заборонені, KDE Connect і виявлення дозволені). Відкрийте порт через `sudo ufw allow PORT`; вимкніть його остаточно за допомогою `sudo touch /etc/sunshine/no-firewall`.
- Якщо ремонт неможливо виконати безпечно, він зупиняється й повідомляє про це; він не вгадує розділ і не перезаписує `fstab` навмання.

## Встановлена система не оновлюється

Системи, встановлені з ISO 2026 року (`sunshine-base` 0.9 і новіші), можуть застрягти на одному з трьох, бо ключ підпису, канал пакунків і файли, які записала синхронізація інструментів, змінилися вже після встановлення:

| Що каже `sunshine-update` | У чому причина |
|---|---|
| `not a good signature by a trusted key`, `the manifest signature is not valid: refusing this release` | система довіряє лише старішим ключам підпису, а поточний випуск підписано ключем 2026-D |
| `cannot resolve "sunshine-starmap>=..." a dependency of "sunshine-base"` | пакунок, що оновлюється зі свого джерела, старіший за той, якого вимагала база (`sunshine-base` 0.9-50 і новіші не вимагають мінімальних версій) |
| `sunshine-base: /usr/share/... exists in filesystem` | файли, які встановила синхронізація інструментів як звичайні копії, тепер належать пакунку `sunshine-base`, а старий засіб оновлення не вміє їх перебрати |

**Виправлення — один скрипт.** Йому потрібне лише те, що в такій системі вже є (bash, curl, gnupg, pacman, repo-keys):

```sh
curl -fsSLO https://raw.githubusercontent.com/tak0dan/SunshineOS/main/tools/sunshine-recover.sh
bash sunshine-recover.sh --check      # лише читає: показує три факти про цю систему
sudo bash sunshine-recover.sh         # виправляє (один раз питає), потім запускає sunshine-update
```

Що він робить, по порядку, зупиняючись на першому кроці, що не вдався:

1. **Довіра.** Завантажує відкритий ключ поточного каналу через HTTPS і приймає його лише тоді, коли повний відбиток точно `D529E172B85954614BE625CDA74372511A583EBA` (2026-D). Записує його в `/etc/repo-keys/sunshine.pins`, після чого `repo-keys` перевіряє підписану історію ключів і базу репозиторію. Якщо перевірка не пройшла, запис знімається. Перш ніж запускати, порівняйте відбиток з тим, що вказано у випусках проєкту.
2. **Канал.** Спрямовує `[sunshine]` у `/etc/pacman.conf` на `repo-2026d` (старий файл зберігається як `pacman.conf.pre-recover`) і оновлює бази.
3. **Оновлення.** Встановлює `sunshine-keyring` (він приносить новий `channels.conf` і закріплені ключі, тож більше цього робити не доведеться), потім виконує повне оновлення. Перезаписує він лише звичайні копії файлів `sunshine-base` або `sunshine-keyring`, яких не має жоден пакунок; будь-який інший конфлікт зупиняє його зі списком.
4. **Оновлення засобу.** Запускає `sunshine-update`.

Те саме можна зробити вручну: візьміть `sunshine.gpg` із випуску `repo-2026d`, перевірте відбиток через `gpg --show-keys`, додайте його до `/etc/repo-keys/sunshine.pins`, виконайте `sudo repo-keys sync --name sunshine --url https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d --populate-trusted /usr/share/pacman/keyrings/sunshine-2026-trusted`, змініть рядок `Server =` у `[sunshine]` на ту саму адресу й виконайте `sudo pacman -Syu`.

Якщо скрипт усе ж зупинився, нічого не видалено: його останні рядки кажуть, на якому кроці й чому. Системи на старішому каналі `repo-2026c` проходять через той самий скрипт. Спершу підключіть зарядку: перерване посередині оновлення пакунків — єдине, що тут виправити не можна.

Новіші версії `sunshine-update` самі впораються з цими випадками: оновлюють ключі підпису перед інструментами, довіряють поточному ключу через `sunshine-trust-repair` (закріплене, перевірене відновлення), пропускають пакунки зі зламаними залежностями й перелічують їх наприкінці, питають перед зупинкою працюючого менеджера пакунків і перебирають звичайні копії файлів `sunshine-base`. Скрипт вище — для систем, чий засіб оновлення старіший.

## Зберіть самі

Потрібні: Docker (ваш користувач у групі `docker`), `git`, `rsync`, близько 30 ГБ вільного місця (нижче 25 ГБ збірка попереджає) на диску та мережа. Нічого не встановлюється на вашу систему й не змінюється в ній.

```sh
git clone https://github.com/tak0dan/SunshineOS
cd SunshineOS
./make-iso.sh          # чисте дерево -> ISO в out/ (продовжує з місця зупинки при повторному запуску)
./make-iso.sh --clean  # відбудувати образ, пакети AUR і навантаження Hyprland з нуля
```

`make-iso.sh` виконує такі кроки, кожен із яких можна запустити й окремо:

| крок | скрипт | результат |
|------|--------|-----------|
| 1. образ збирача | `docker build -t sunshineos-builder .` | контейнер Arch з archiso |
| 2. пакети AUR | `build-aur.sh` (список із `tools/aur-list.sh`) | локальний репозиторій pacman у `repo/` |
| 3. навантаження Hyprland | `tools/import-end4.sh`, `tools/build-venv.sh` | dotfiles, офлайн-репозиторій пакетів і Python venv у `profile/airootfs/usr/share/sunshine/hyprland/` |
| 4. сам ISO | `build.sh` | `out/*.iso` |

Деяких пакетів із `profile/packages.x86_64` та `hyprland/packages.txt` немає в офіційних репозиторіях. `tools/aur-list.sh` визначає, яких саме, а `build-aur.sh` збирає їх з AUR (або з `pkgs/<name>/PKGBUILD`, якщо є локальний). Пакети й завантаження кешуються в `cache/` (змінюється через `SUNSHINE_CACHE`); журнали — в `logs/`. Скрипти повертають усі результати вашому користувачу, тож `sudo` не потрібен.

Якщо залежність AUR зникне, додайте заміну до `DEAD_DEP` на початку `make-iso.sh` (або виправте `PKGBUILD` у `pkgs/`).

### Збірка через Docker Compose

`docker/` збирає ISO зі щойно отриманих джерел і перевіряє завантаження; див. [docker/README.md](docker/README.md).

### Перевірка перед повільною збіркою

Випуск ISO збирається значно довше за тестовий через стиснення. Більшість проблем видно і без нього:

```sh
FAST=1 ./build.sh     # тестовий образ, легке стиснення, пишеться в out/fast/
test/smoke.sh         # запускає його без графіки в QEMU без підключення до мережі (близько 3 хвилин)
```

`test/smoke.sh` перевіряє, що система завантажується й заспокоюється офлайн, не має збійних служб, що файли пакетів зберегли права доступу, що працюють D-Bus, NetworkManager і менеджер входу, та що запускається сеанс середовища (знімок екрана в `test/tmp/smoke/`). Запускайте його перед кожною збіркою випуску. Інші скрипти в `test/` завантажують ISO в QEMU з UEFI чи BIOS, під’єднують одноразові диски й керують інсталятором.

## Публікація

ISO зберігається в GitHub Releases частинами (GitHub не приймає файли від 2 ГіБ), а Cloudflare Worker віддає найновіший випуск одним файлом, тож кнопка завантаження на сайті — звичайне посилання.

```sh
tools/release-github.sh     # розрізає out/*.iso на частини та створює GitHub Release (DRY=1 — лише показати)
SITE_DIR=<клон репозиторію сайту> DOWNLOAD_URL=<адреса Worker> JSON_ONLY=1 tools/release-github.sh   # записує випуск у release.json сайту
```

- `worker/iso-download.js` — код Worker (розгортається в панелі Cloudflare; читає `release.json` сайту).
- Опублікована назва: `SunshineOS_<D>.<M>.<місяці>.<велике>.<мале>_<Release|Beta|Testing>_<дата>.iso`: `<D>.<M>` і `<місяці>` походять від опорної дати нумерації в локальному файлі `ANCHOR`, якого немає в git (`<D>.<M>` — її день і місяць, `<місяці>` — повні місяці від неї до дати випуску); `<велике>.<мале>` — лічильники поколінь у файлі `VERSION`; канал — `Release`, якщо не задано `SUNSHINE_CHANNEL=Beta|Testing`. Кнопка завантаження віддає лише файли `Release`.
- Щоб з’єднати частини вручну: `cat SunshineOS_*.iso.part* > SunshineOS.iso`, потім `sha256sum -c` зі файлом `.sha256`.
- Сайт читає `release.json`, тож версія, назва файлу, архітектура й розмір на його кнопці завжди відповідають найновішому випуску.

## Структура репозиторію

| Шлях | Призначення |
| --- | --- |
| `profile/` | Профіль archiso: `packages.x86_64`, `profiledef.sh`, `pacman.conf`, конфігурації завантаження (`grub/`, `syslinux/`, `efiboot/`) та `airootfs/` (файли живої системи) |
| `profile/airootfs/usr/local/bin/` | Команди Sunshine і кроки інсталятора |
| `profile/airootfs/etc/calamares/` | Налаштування інсталятора, модулі та брендинг |
| `hyprland/` | Список пакетів навантаження Hyprland |
| `overlay/` | Джерело правди для файлів, накладених на систему: `system/` (копіюється в `profile/airootfs/` скриптом `tools/sync-overlay.sh` під час кожної збірки), `skel/` (налаштування користувача), `sirius/` (лише Sirius) |
| `pkgs/` | `PKGBUILD` локальних пакетів |
| `branding/` | Логотипи, значки, шпалери, джерела теми GRUB |
| `build.sh`, `make-iso.sh`, `build-aur.sh`, `Dockerfile` | Збірка в контейнері |
| `tools/` | Скрипти імпорту, генерації графіки, venv і випуску |
| `test/` | `static.sh` (перед кожною збіркою; потрібні `SUNSHINE_KEYRING_SRC` і `SUNSHINE_REPO_SRC`), `wsl-static.sh`, а також тести завантаження, встановлення та smoke в QEMU з одноразовими дисками |
| `worker/` | Cloudflare Worker, що віддає ISO одним файлом |

Сайт — у [tak0dan/sunshineos-site](https://github.com/tak0dan/sunshineos-site). Конфігурація Hyprland походить із [Sunshine_end4_Dots](https://github.com/tak0dan/Sunshine_end4_Dots), створеного на основі [dots-hyprland від end-4](https://github.com/end-4/dots-hyprland).

## Ліцензії

- **Код:** GPL-3.0-or-later ([LICENSE](LICENSE)).
- **Мережева служба** (`worker/`, Worker завантаження): AGPL-3.0-or-later ([worker/LICENSE](worker/LICENSE)).
- **Зображення** та інші графічні елементи: [SunshineOS Image License](https://github.com/tak0dan/sunshine-plasma-theme/blob/main/usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE), а не ліцензії коду.
- Сторонні матеріали зберігають ліцензії та повідомлення своїх авторів.

---

## Stay with Ukraine — залишайтеся з Україною

[![#StayWithUkraine](https://img.shields.io/badge/%F0%9F%87%BA%F0%9F%87%A6-%23StayWithUkraine-0057b7?style=for-the-badge&labelColor=ffd700)](https://unitedhelpukraine.org/how-you-can-help/)

<img src="docs/img/ukraine-uk.svg" alt="Країну творця, Україну, росія вторглася в 2014 році, а в 2022 — повномасштабно. Війна триває. #russiaIsATerroristState" width="100%">

[Буча](https://uk.wikipedia.org/wiki/Бучанська_різанина) · [Ірпінь](https://uk.wikipedia.org/wiki/Битва_за_Ірпінь) · [Крим](https://uk.wikipedia.org/wiki/Анексія_Криму_(2014)) · [Донецьк і Луганськ](https://uk.wikipedia.org/wiki/Війна_на_сході_України) · [Кримські татари](https://uk.wikipedia.org/wiki/Депортація_кримських_татар) · [Викрадені діти](https://uk.wikipedia.org/wiki/Викрадення_дітей_під_час_російського_вторгнення_в_Україну) · [Воєнні злочини](https://uk.wikipedia.org/wiki/Воєнні_злочини_Росії) · [Повномасштабне вторгнення](https://uk.wikipedia.org/wiki/Російське_вторгнення_в_Україну_(з_2022))

**[Як допомогти →](https://unitedhelpukraine.org/how-you-can-help/)**

<p align="center"><b>#StayWithUkraine</b> &nbsp;·&nbsp; <b>#russiaIsATerroristState</b></p>
