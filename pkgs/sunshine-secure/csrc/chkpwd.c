/* sunshine-pepper-chkpwd: setuid-root checker used by pam_sunshine_pepper (same trust pattern as unix_chkpwd).
 * usage: sunshine-pepper-chkpwd USER          password on stdin (NUL- or EOF-terminated), never argv/env
 *        sunshine-pepper-chkpwd --bench COST   root only: milliseconds for one yescrypt hash at COST
 * exit: 0 verified, 1 wrong password, 2 account is not peppered (caller falls back to pam_unix), 3 error (fail closed) */
#define _GNU_SOURCE
#include <shadow.h>
#include "pepper.h"
#include <crypt.h>
#include <fcntl.h>
#include <pwd.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <time.h>
#include <fcntl.h>
#include <unistd.h>

enum { OK = 0, BAD = 1, IGNORE_ = 2, ERR = 3 };

static int read_pw(char *buf, size_t *len)
{
    size_t n = 0; ssize_t r;
    while (n < SP_PW_MAX + 1) {
        r = read(0, buf + n, SP_PW_MAX + 1 - n);
        if (r < 0) return -1;                      /* a closed or broken stdin is an error, never an empty password */
        if (r == 0) break;
        n += (size_t)r;
        if (memchr(buf, 0, n)) break;              /* the module ends the password with a NUL: do not wait for EOF */
    }
    if (n > SP_PW_MAX) return -1;                  /* too long: refuse instead of truncating */
    char *z = memchr(buf, 0, n);
    *len = z ? (size_t)(z - buf) : n;
    return 0;
}

static int lock_secure(void)
{
    char p[512];
    sp_path(p, sizeof p, "/etc/sunshine/secure/.lock");
    int fd = open(p, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) return -1;
    for (int i = 0; i < 50; i++) {                 /* at most 5 s: a stopped holder must not freeze every login (review F2) */
        if (flock(fd, LOCK_EX | LOCK_NB) == 0) return fd;
        usleep(100000);
    }
    close(fd);
    return -1;
}

/* write the new hash only if shadow still holds the hash that was verified (a password change in between wins), under the
 * shadow-utils lock as well; shadow first, then the account state (a torn state is tolerated by the verifier below) */
static int commit(const char *user, const char *verified, const char *nh, const char *state)
{
    char cur[512];
    int rc = -1, lk = lock_secure();
    if (lk < 0) return -1;
#ifndef SP_TESTING
    if (lckpwdf() != 0) { close(lk); return -1; }
#endif
    if (sp_read_shadow_hash(user, cur, sizeof cur) == 0 && sp_streq_ct(cur, verified) && sp_rewrite_shadow(user, nh) == 0)
        rc = sp_set_account(user, state);
#ifndef SP_TESTING
    ulckpwdf();
#endif
    close(lk);
    return rc;
}

/* faillock-style exponential backoff per account: 3 free tries, then 1 s, 2 s, 4 s ... capped at 300 s (the faillock unlock_time).
 * Accounts with uid 0 are never blocked, so an attacker cannot lock root out. A blocked call answers "wrong" without hashing. */
#define BO_FREE 3
#define BO_CAP 300
static int bo_open(const char *user)
{
    char dir[512], p[640];
    sp_path(dir, sizeof dir, "/run/sunshine-secure");
#ifdef SP_TESTING
    { char par[512]; sp_path(par, sizeof par, "/run"); mkdir(par, 0700); }
#endif
    mkdir(dir, 0700);
    snprintf(p, sizeof p, "%s/%s", dir, user);
    int fd = open(p, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd >= 0 && flock(fd, LOCK_EX) < 0) { close(fd); return -1; }
    return fd;
}
static int bo_blocked(int fd)
{
    char b[64] = {0}; long cnt = 0, last = 0;
    if (pread(fd, b, sizeof b - 1, 0) > 0) sscanf(b, "%ld %ld", &cnt, &last);
    if (cnt <= BO_FREE) return 0;
    long wait = 1L << (cnt - BO_FREE - 1 > 20 ? 20 : cnt - BO_FREE - 1);
    if (wait > BO_CAP) wait = BO_CAP;
    return time(NULL) < last + wait;
}
static void bo_record(int fd, int rc)
{
    char b[64] = {0}; long cnt = 0, last = 0;
    if (pread(fd, b, sizeof b - 1, 0) > 0) sscanf(b, "%ld %ld", &cnt, &last);
    if (rc == ERR) return;                         /* errors (lost pepper, bad file) are not guesses */
    if (ftruncate(fd, 0)) return;
    if (rc != BAD) return;                         /* success: counter cleared (file emptied) */
    snprintf(b, sizeof b, "%ld %ld\n", cnt < 1000 ? cnt + 1 : cnt, (long)time(NULL));
    if (pwrite(fd, b, strlen(b), 0) < 0) return;
}

/* the account is still hashed the plain way: verify that hash, then store the peppered one */
static int migrate(const char *user, const char *pw, size_t pwlen, const char *stored)
{
    unsigned char key[SP_KEYLEN];
    unsigned cur = sp_current_version();
    int rc = ERR;
    if (!cur || sp_load_pepper(cur, key)) return ERR;
    if (stored[0] != '$') { rc = BAD; goto out; }
    struct crypt_data *cd = calloc(1, sizeof *cd);
    if (!cd) goto out;
    char *h = crypt_r(pw, stored, cd);
    int ok = h && h[0] != '*' && sp_streq_ct(h, stored);
    explicit_bzero(cd, sizeof *cd); free(cd);
    if (!ok) {
        /* torn state of an earlier run (shadow already peppered, account file still "pending"): repair it, never lock out */
        if (sp_verify(key, user, pw, pwlen, stored) == 1) { char s2[16]; snprintf(s2, sizeof s2, "%u", cur); sp_set_account(user, s2); rc = OK; }
        else rc = BAD;
        goto out;
    }
    char nh[512], st[16];
    rc = OK;                                       /* the plain hash verified: a failed rewrite leaves the account "pending", never a lockout */
    if (sp_hash(key, user, pw, pwlen, sp_read_cost(), nh, sizeof nh)) goto out;
    snprintf(st, sizeof st, "%u", cur);
    commit(user, stored, nh, st);
out:
    explicit_bzero(key, sizeof key);
    return rc;
}

/* rotation: a verified login on an old pepper version moves the account to the current one */
static void rehash(const char *user, const char *pw, size_t pwlen, unsigned ver, const char *stored)
{
    unsigned cur = sp_current_version();
    unsigned char key[SP_KEYLEN];
    char nh[512], st[16];
    if (cur <= ver || sp_load_pepper(cur, key)) return;
    snprintf(st, sizeof st, "%u", cur);
    if (sp_hash(key, user, pw, pwlen, sp_read_cost(), nh, sizeof nh) == 0) commit(user, stored, nh, st);
    explicit_bzero(key, sizeof key);
}

int main(int argc, char **argv)
{
#ifdef SP_TESTING
    char *keep = getenv("SP_ROOT") ? strdup(getenv("SP_ROOT")) : NULL;
#endif
    clearenv();
#ifdef SP_TESTING
    if (keep) setenv("SP_ROOT", keep, 1);
#endif
    prctl(PR_SET_DUMPABLE, 0);
    setrlimit(RLIMIT_CORE, &(struct rlimit){0, 0});
    umask(077);
    /* the caller owns this process (real uid): it may signal us and set our limits. Become fully root, drop its limits (review F2). */
    uid_t caller = getuid();
    if (geteuid() == 0 && setresuid(0, 0, 0)) return ERR;
    for (int r = 0; r < 1; r++) {
        setrlimit(RLIMIT_FSIZE, &(struct rlimit){RLIM_INFINITY, RLIM_INFINITY});
        setrlimit(RLIMIT_CPU, &(struct rlimit){RLIM_INFINITY, RLIM_INFINITY});
        setrlimit(RLIMIT_NOFILE, &(struct rlimit){1024, 1024});
    }
    close_range(3, ~0U, 0);
    for (int fd = 0; fd < 3; fd++) if (fcntl(fd, F_GETFD) < 0) { int n = open("/dev/null", O_RDWR); if (n != fd) return ERR; }
    signal(SIGPIPE, SIG_IGN);
    signal(SIGXFSZ, SIG_IGN);

    if (argc == 3 && !strcmp(argv[1], "--bench")) {
        if (caller != 0) return ERR;
        unsigned char k[SP_KEYLEN] = {1}; char h[256];
        struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a);
        if (sp_hash(k, "bench", "benchmark", 9, atoi(argv[2]), h, sizeof h)) return ERR;
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%ld\n", (long)((b.tv_sec - a.tv_sec) * 1000 + (b.tv_nsec - a.tv_nsec) / 1000000));
        return OK;
    }
    int want_vault = argc == 3 && !strcmp(argv[1], "--vault-secret");
    if (!(argc == 2 || want_vault) || !argv[argc - 1][0] || strlen(argv[argc - 1]) > 255) return ERR;
    const char *user = argv[argc - 1];
    /* like unix_chkpwd: a non-root caller may only check its own account */
    if (caller != 0) {
        struct passwd *me = getpwuid(caller);
        if (!me || strcmp(me->pw_name, user)) return ERR;
    }

    size_t cap = SP_PW_MAX + 2;
    char *pw = calloc(1, cap);
    size_t pwlen = 0;
    if (!pw) return ERR;
    mlock(pw, cap);                                /* best effort: RLIMIT_MEMLOCK may forbid it */
    if (read_pw(pw, &pwlen)) { explicit_bzero(pw, cap); return ERR; }

    int rc = ERR;
    unsigned ver = 0;
    unsigned char key[SP_KEYLEN] = {0};
    char stored[512] = {0};
    int acc = sp_account(user, &ver);
    int bo = -1;
    struct passwd *pwe = getpwnam(user);
    if (acc != SP_ACC_NONE && pwe && pwe->pw_uid != 0 && !strchr(user, '/') && user[0] != '.') {
        bo = bo_open(user);
        if (bo >= 0 && bo_blocked(bo)) { close(bo); explicit_bzero(pw, cap); return BAD; }
    }
    if (acc == SP_ACC_NONE) rc = IGNORE_;
    else if (acc < 0 || sp_read_shadow_hash(user, stored, sizeof stored)) rc = ERR;
    else if (acc == SP_ACC_PENDING) rc = migrate(user, pw, pwlen, stored);
    else if (sp_load_pepper(ver, key)) rc = ERR;   /* listed account without its pepper: fail closed, never fall back */
    else if (acc == SP_ACC_UNPEPPER) {
        /* disable: verify the peppered hash, then store a plain one and drop the account from the list */
        int v = sp_verify(key, user, pw, pwlen, stored);
        rc = v < 0 ? ERR : v ? OK : BAD;
        if (rc == OK) {
            char nh[512];
            if (sp_plain_hash(pw, sp_read_cost(), nh, sizeof nh) == 0) {
                int lk = lock_secure();
                if (lk >= 0) { if (sp_rewrite_shadow(user, nh) == 0) sp_set_account(user, NULL); close(lk); }
            }
        }
    } else {
        int v = sp_verify(key, user, pw, pwlen, stored);
        rc = v < 0 ? ERR : v ? OK : BAD;
        if (rc == BAD) {                               /* torn rotation: shadow already on the current version, account file still on the old one */
            unsigned cur = sp_current_version(); unsigned char k2[SP_KEYLEN];
            if (cur > ver && sp_load_pepper(cur, k2) == 0 && sp_verify(k2, user, pw, pwlen, stored) == 1) {
                char s2[16]; snprintf(s2, sizeof s2, "%u", cur); sp_set_account(user, s2); rc = OK;
            }
            explicit_bzero(k2, sizeof k2);
        } else if (rc == OK) rehash(user, pw, pwlen, ver, stored);   /* a failure here never fails the login */
    }

    if (want_vault && rc == OK && acc == SP_ACC_PEPPERED) {      /* release the vault secret only for a verified, peppered account */
        unsigned vv = sp_vault_version(); unsigned char vk[SP_KEYLEN]; char out[65];
        if (vv && sp_load_pepper(vv, vk) == 0 && sp_derive(vk, "sunshine-vault-v1", user, out) == 0) puts(out); else rc = ERR;
        explicit_bzero(vk, sizeof vk); explicit_bzero(out, sizeof out);
    } else if (want_vault && rc == OK) rc = IGNORE_;
    if (bo >= 0) { bo_record(bo, rc); close(bo); }
    explicit_bzero(pw, cap);
    explicit_bzero(key, sizeof key);
    explicit_bzero(stored, sizeof stored);
    return rc;
}
