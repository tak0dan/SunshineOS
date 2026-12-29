/* pam_sunshine_pepper: auth = ask sunshine-pepper-chkpwd; password = hand pam_unix the pre-hash; "restore" puts the real password back.
 * auth return codes: PAM_SUCCESS (verified), PAM_AUTH_ERR (listed account, wrong password or pepper unavailable),
 * PAM_IGNORE (account not peppered: the stack continues with pam_unix). */
#define _GNU_SOURCE
#include "pepper.h"
#include <errno.h>
#include <security/pam_ext.h>
#include <security/pam_modules.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef SP_HELPER
#define SP_HELPER "/usr/lib/sunshine/sunshine-pepper-chkpwd"
#endif

static void wipe_cb(pam_handle_t *h, void *d, int err) { (void)h; (void)err; if (d) { explicit_bzero(d, strlen(d)); free(d); } }

static int run_helper(const char *user, const char *pw)
{
    int p[2]; pid_t pid;
    const char *helper = SP_HELPER;
#ifdef SP_TESTING
    if (getenv("SP_HELPER")) helper = getenv("SP_HELPER");
#endif
    if (pipe(p)) return 3;
    if ((pid = fork()) < 0) { close(p[0]); close(p[1]); return 3; }
    if (!pid) {
        dup2(p[0], 0); close(p[0]); close(p[1]);
        execl(helper, helper, user, (char *)NULL);
        _exit(3);
    }
    close(p[0]);
    void (*old)(int) = signal(SIGPIPE, SIG_IGN);
    size_t n = strlen(pw) + 1; const char *q = pw;
    while (n) { ssize_t w = write(p[1], q, n); if (w <= 0) break; q += w; n -= (size_t)w; }
    close(p[1]);
    signal(SIGPIPE, old);
    int st = 0;
    while (waitpid(pid, &st, 0) < 0 && errno == EINTR) ;
    return WIFEXITED(st) ? WEXITSTATUS(st) : 3;
}

PAM_EXTERN int pam_sm_authenticate(pam_handle_t *h, int flags, int argc, const char **argv)
{
    (void)flags; (void)argc; (void)argv;
    const char *user, *pw = NULL;
    if (pam_get_user(h, &user, NULL) != PAM_SUCCESS || !user) return PAM_AUTH_ERR;
    if (pam_get_authtok(h, PAM_AUTHTOK, &pw, NULL) != PAM_SUCCESS || !pw) return PAM_AUTH_ERR;
    switch (run_helper(user, pw)) {
    case 0: return PAM_SUCCESS;
    case 2: return PAM_IGNORE;
    default: return PAM_AUTH_ERR;               /* 1 wrong, 3 error: both fail */
    }
}

PAM_EXTERN int pam_sm_setcred(pam_handle_t *h, int f, int c, const char **v) { (void)h; (void)f; (void)c; (void)v; return PAM_SUCCESS; }

/* PRELIM_CHECK verifies the old password through the helper and gives pam_unix its pre-hash;
 * UPDATE swaps the new password for its pre-hash (the real one is kept so that "restore" can put it back). */
PAM_EXTERN int pam_sm_chauthtok(pam_handle_t *h, int flags, int argc, const char **argv)
{
    int restore = 0;
    for (int i = 0; i < argc; i++) if (!strcmp(argv[i], "restore")) restore = 1;
    const char *user;
    if (pam_get_user(h, &user, NULL) != PAM_SUCCESS || !user) return PAM_AUTHTOK_ERR;
    if (restore) {
        const void *orig = NULL;
        if (pam_get_data(h, "sunshine_pepper_orig", (const void **)&orig) == PAM_SUCCESS && orig)
            return pam_set_item(h, PAM_AUTHTOK, orig) == PAM_SUCCESS ? PAM_SUCCESS : PAM_AUTHTOK_ERR;
        return PAM_SUCCESS;
    }
    unsigned ver = 0;
    int acc = sp_account(user, &ver);
    if (acc < 0) return PAM_AUTHTOK_ERR;
    /* not listed, or not migrated yet (the next login re-hashes with the pepper): the plain way */
    if (acc == SP_ACC_NONE || acc == SP_ACC_PENDING) return PAM_IGNORE;
    if (geteuid() != 0) return PAM_AUTHTOK_ERR;  /* only root-run passwd/chpasswd can write the shadow file anyway */
    unsigned char key[SP_KEYLEN]; char pre[SP_PREHASH_LEN + 1];
    if (sp_load_pepper(ver, key)) return PAM_AUTHTOK_ERR;
    int rc = PAM_AUTHTOK_ERR;
    if (flags & PAM_PRELIM_CHECK) {
        const char *old = NULL;
        if (pam_get_authtok(h, PAM_OLDAUTHTOK, &old, NULL) == PAM_SUCCESS && old && run_helper(user, old) == 0 &&
            !sp_prehash(key, SP_KEYLEN, user, old, strlen(old), pre) && pam_set_item(h, PAM_OLDAUTHTOK, pre) == PAM_SUCCESS)
            rc = PAM_SUCCESS;
    } else if (flags & PAM_UPDATE_AUTHTOK) {
        const char *nw = NULL;
        if (pam_get_authtok(h, PAM_AUTHTOK, &nw, NULL) == PAM_SUCCESS && nw &&
            !sp_prehash(key, SP_KEYLEN, user, nw, strlen(nw), pre)) {
            char *keep = strdup(nw);
            if (keep && pam_set_data(h, "sunshine_pepper_orig", keep, wipe_cb) == PAM_SUCCESS &&
                pam_set_item(h, PAM_AUTHTOK, pre) == PAM_SUCCESS) rc = PAM_SUCCESS;
        }
    } else rc = PAM_SUCCESS;
    explicit_bzero(key, sizeof key); explicit_bzero(pre, sizeof pre);
    return rc;
}
