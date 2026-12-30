#define _GNU_SOURCE
/* libpam harness (test build only): pamtest CONFDIR SERVICE auth USER PW | chauthtok USER OLD NEW */
#include <security/pam_appl.h>
#include <stdio.h>
#include <stdlib.h>
#define _GNU_SOURCE
#include <string.h>

struct ans { const char *pw, *old, *nw; };
static int conv(int n, const struct pam_message **m, struct pam_response **r, void *d)
{
    struct ans *a = d;
    *r = calloc(n, sizeof **r);
    for (int i = 0; i < n; i++) {
        if (m[i]->msg_style != PAM_PROMPT_ECHO_OFF && m[i]->msg_style != PAM_PROMPT_ECHO_ON) continue;
        const char *t = m[i]->msg, *s;
        if (strcasestr(t, "current") || strcasestr(t, "old")) s = a->old;
        else if (strcasestr(t, "retype") || strcasestr(t, "again")) s = a->nw;
        else if (strcasestr(t, "new")) s = a->nw;
        else s = a->pw;
        (*r)[i].resp = strdup(s ? s : "");
    }
    return PAM_SUCCESS;
}

int main(int argc, char **argv)
{
    if (argc < 6) return 64;
    struct ans a = {0};
    struct pam_conv c = { conv, &a };
    pam_handle_t *h; int rc;
    const char *mode = argv[3], *user = argv[4];
    if (!strcmp(mode, "auth") || !strcmp(mode, "authacct")) a.pw = argv[5]; else { a.old = argv[5]; a.nw = argc > 6 ? argv[6] : ""; }
    if ((rc = pam_start_confdir(argv[2], user, &c, argv[1], &h)) != PAM_SUCCESS) return 70;
    if (!strcmp(mode, "authacct")) { rc = pam_authenticate(h, 0); if (rc == PAM_SUCCESS) rc = pam_acct_mgmt(h, 0); }
    else rc = !strcmp(mode, "auth") ? pam_authenticate(h, 0) : pam_chauthtok(h, 0);
    printf("%s\n", pam_strerror(h, rc));
    pam_end(h, rc);
    return rc == PAM_SUCCESS ? 0 : 1;
}
