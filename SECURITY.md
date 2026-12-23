[English](SECURITY.md) · [Українська](#українська) · [Español](#español) · [Français](#français)

# Security policy

## Report a vulnerability privately

Use GitHub private vulnerability reporting: **Security → Report a vulnerability** at
<https://github.com/tak0dan/SunshineOS/security/advisories/new>. Only the maintainer sees it. Do not open a public issue or Discussion for a vulnerability.

Include: the Sunshine OS version and sun, what you can do that you should not be able to do, the steps, and the output of `sunshine-doctor` with personal data removed.

## What to expect

- An acknowledgement of the report, then a first assessment, as soon as the one maintainer can. There is no paid response-time guarantee.
- A fix goes into the `[sunshine]` repository (and the next ISO when the image is affected); the advisory is published after the fix is available, with credit if you want it.
- Please give us a reasonable time to fix before you publish.

## Supported versions

| Version | Security fixes |
|---|---|
| The newest published ISO and the current `[sunshine]` repository | yes |
| Older ISOs | update the installed system (`sunshine-update`); the repository carries the fixes |

Vulnerabilities in Arch Linux, Calamares or other upstream software belong to their upstream projects; tell us as well if the Sunshine package or configuration makes them worse.

Signing keys, tokens and passwords are never in the repository. If you find one, report it the same private way.

## Українська

Повідомляйте про вразливості приватно: **Security → Report a vulnerability** у репозиторії (посилання вище). Не створюйте публічний issue чи Discussion. Вкажіть версію Sunshine OS і сонце, кроки та вивід `sunshine-doctor` без персональних даних. Виправлення потрапляє до репозиторію `[sunshine]` і наступного ISO; публікація — після виправлення.

## Español

Informa de las vulnerabilidades en privado: **Security → Report a vulnerability** en el repositorio (enlace arriba). No abras una incidencia ni una Discussion públicas. Indica la versión de Sunshine OS y el sol, los pasos y la salida de `sunshine-doctor` sin datos personales. La corrección llega al repositorio `[sunshine]` y a la siguiente ISO; se publica después de la corrección.

## Français

Signalez les vulnérabilités en privé : **Security → Report a vulnerability** dans le dépôt (lien ci-dessus). N'ouvrez pas de ticket ni de Discussion publics. Indiquez la version de Sunshine OS et le soleil, les étapes et la sortie de `sunshine-doctor` sans données personnelles. Le correctif arrive dans le dépôt `[sunshine]` et la prochaine ISO ; la publication a lieu après le correctif.
