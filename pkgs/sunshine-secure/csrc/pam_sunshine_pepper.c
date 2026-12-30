/* pam_sunshine_pepper: auth = ask sunshine-pepper-chkpwd; password = hand pam_unix the pre-hash; "restore" puts the real password back.
 * auth return codes: PAM_SUCCESS (verified), PAM_AUTH_ERR (listed account, wrong password or pepper unavailable),
 * PAM_IGNORE (account not peppered: the stack continues with pam_unix). */
#define _GNU_SOURCE
#include "pepper.h"
#include <errno.h>
#include <fcntl.h>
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
    if (pipe2(p, O_CLOEXEC)) return 3;
    /* a caller that ignores SIGCHLD or reaps every child would make waitpid fail: never read that as "exit 0" (review F1) */
    struct sigaction dfl = { .sa_handler = SIG_DFL }, oldchld, ign = { .sa_handler = SIG_IGN }, oldpipe;
    sigemptyset(&dfl.sa_mask); sigemptyset(&ign.sa_mask);
    sigaction(SIGCHLD, &dfl, &oldchld); sigaction(SIGPIPE, &ign, &oldpipe);
    int rc = 3;
    if ((pid = fork()) < 0) goto done;
    if (!pid) {
        if (p[0] != 0) dup2(p[0], 0);              /* dup2 clears close-on-exec on fd 0 */
        else fcntl(0, F_SETFD, 0);
        if (geteuid() == 0) { if (setresuid(0, 0, 0)) _exit(3); }   /* privileged caller (su, polkit helper): act as root like pam_unix */
        execl(helper, helper, user, (char *)NULL);
        _exit(127);                                 /* helper missing/unexecutable: distinct from an error of the check */
    }
    close(p[0]); p[0] = -1;
    size_t n = strlen(pw) + 1; const char *q = pw;
    while (n) { ssize_t w = write(p[1], q, n); if (w <= 0) break; q += w; n -= (size_t)w; }
    close(p[1]); p[1] = -1;
    int st = -1; pid_t w;
    while ((w = waitpid(pid, &st, 0)) < 0 && errno == EINTR) ;
    rc = (w == pid && WIFEXITED(st)) ? WEXITSTATUS(st) : 3;
done:
    if (p[0] >= 0) close(p[0]);
    if (p[1] >= 0) close(p[1]);
    sigaction(SIGCHLD, &oldchld, NULL); sigaction(SIGPIPE, &oldpipe, NULL);
    return rc;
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
    case 127: return PAM_IGNORE;                 /* no checker: peppered accounts still fail (their hash cannot match in pam_unix), others log in (review N10) */
    case 4: return PAM_MAXTRIES;                 /* backoff: not counted by faillock (control maxtries=die) */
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
    /* not listed, or not migrated yet (the next login re-hashes with the pepper): the plain way. In the UPDATE phase the new password is
     * asked for first and the state re-read afterwards, so that a login or `enable` during root's prompt cannot change the answer (review H1) */
    if ((acc == SP_ACC_NONE || acc == SP_ACC_PENDING) && !(flags & PAM_UPDATE_AUTHTOK)) return PAM_IGNORE;
    if (geteuid() != 0 && acc != SP_ACC_NONE && acc != SP_ACC_PENDING) return PAM_AUTHTOK_ERR;  /* only root-run passwd/chpasswd can write the shadow file anyway */
    unsigned char key[SP_KEYLEN]; char pre[SP_PREHASH_LEN + 1];
    int rc = PAM_AUTHTOK_ERR;
    if (flags & PAM_PRELIM_CHECK) {
        const char *old = NULL;
        if (getuid() == 0 && !(flags & PAM_CHANGE_EXPIRED_AUTHTOK)) return PAM_SUCCESS;   /* root resets a forgotten password, as with pam_unix (review F9) */
        if (pam_get_authtok(h, PAM_OLDAUTHTOK, &old, NULL) != PAM_SUCCESS || !old) return PAM_AUTHTOK_ERR;
        int hr = run_helper(user, old);             /* verifying may also rotate or un-pepper the account (first passwd after rotate/disable) */
        if (hr != 0 && hr != 2) return PAM_AUTHTOK_ERR;
        acc = sp_account(user, &ver);               /* so the state is read AFTER the check */
        if (acc == SP_ACC_NONE || hr == 2) return PAM_SUCCESS;   /* plain hash now: pam_unix compares the raw old password */
        if (acc < 0 || sp_load_pepper(ver, key)) return PAM_AUTHTOK_ERR;
        if (!sp_prehash(key, SP_KEYLEN, user, old, strlen(old), pre) && pam_set_item(h, PAM_OLDAUTHTOK, pre) == PAM_SUCCESS) rc = PAM_SUCCESS;
    } else if (flags & PAM_UPDATE_AUTHTOK) {
        const char *nw = NULL;
        if (pam_get_authtok(h, PAM_AUTHTOK, &nw, NULL) != PAM_SUCCESS || !nw) return PAM_AUTHTOK_ERR;
        acc = sp_account(user, &ver);               /* re-read after the prompt: root may have changed the account meanwhile (review N13) */
        if (acc == SP_ACC_NONE || acc == SP_ACC_PENDING) return PAM_IGNORE;
        if (geteuid() != 0) return PAM_AUTHTOK_ERR;
        if (acc < 0 || strlen(nw) < 8 || sp_load_pepper(ver, key) || sp_prehash(key, SP_KEYLEN, user, nw, strlen(nw), pre)) { explicit_bzero(key, sizeof key); explicit_bzero(pre, sizeof pre); return PAM_AUTHTOK_ERR; }
        char *keep = strdup(nw);
        if (keep && pam_set_data(h, "sunshine_pepper_orig", keep, wipe_cb) == PAM_SUCCESS &&
            pam_set_item(h, PAM_AUTHTOK, pre) == PAM_SUCCESS) rc = PAM_SUCCESS;
    } else return PAM_SUCCESS;
    explicit_bzero(key, sizeof key); explicit_bzero(pre, sizeof pre);
    return rc;
}
