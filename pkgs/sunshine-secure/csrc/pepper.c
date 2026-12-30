#define _GNU_SOURCE
#include "pepper.h"
#include <crypt.h>
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <openssl/crypto.h>
#include <openssl/hmac.h>
#include <shadow.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/random.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#ifdef SP_TESTING
const char *sp_root(void) { const char *r = getenv("SP_ROOT"); return r ? r : ""; }
#endif

void sp_path(char *buf, size_t n, const char *rel) { snprintf(buf, n, "%s%s", sp_root(), rel); }

static const char B64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

int sp_prehash(const unsigned char *key, size_t klen, const char *user, const char *pw, size_t pwlen,
               char out[SP_PREHASH_LEN + 1])
{
    static const char dom[] = "sunshine-pepper-v1";   /* the NUL after it is part of the message */
    if (!key || klen != SP_KEYLEN || !user || !pw || pwlen > SP_PW_MAX || memchr(user, 0, 1) == user) return -1;
    size_t ul = strlen(user), ml = sizeof dom + ul + 1 + pwlen;
    unsigned char *m = malloc(ml), mac[32];
    unsigned int mlen = 0;
    if (!m) return -1;
    memcpy(m, dom, sizeof dom);
    memcpy(m + sizeof dom, user, ul + 1);
    memcpy(m + sizeof dom + ul + 1, pw, pwlen);
    unsigned char *r = HMAC(EVP_sha256(), key, (int)klen, m, ml, mac, &mlen);
    explicit_bzero(m, ml); free(m);
    if (!r || mlen != 32) return -1;
    int o = 0;
    for (int i = 0; i < 30; i += 3) {
        unsigned v = mac[i] << 16 | mac[i + 1] << 8 | mac[i + 2];
        out[o++] = B64[v >> 18]; out[o++] = B64[v >> 12 & 63]; out[o++] = B64[v >> 6 & 63]; out[o++] = B64[v & 63];
    }
    unsigned v = mac[30] << 16 | mac[31] << 8;                 /* 2 trailing bytes -> 3 chars */
    out[o++] = B64[v >> 18]; out[o++] = B64[v >> 12 & 63]; out[o++] = B64[v >> 6 & 63];
    out[o] = 0;
    explicit_bzero(mac, sizeof mac);
    return 0;
}

int sp_streq_ct(const char *a, const char *b)
{
    size_t la = strlen(a), lb = strlen(b);
    if (la != lb) return 0;
    return CRYPTO_memcmp(a, b, la) == 0;
}

int sp_verify(const unsigned char *key, const char *user, const char *pw, size_t pwlen, const char *stored)
{
    char pre[SP_PREHASH_LEN + 1];
    struct crypt_data *cd = calloc(1, sizeof *cd);
    if (!cd || !stored || stored[0] != '$') { free(cd); return -1; }       /* locked ("!", "*") and empty hashes never verify */
    if (sp_prehash(key, SP_KEYLEN, user, pw, pwlen, pre)) { free(cd); return -1; }
    char *h = crypt_r(pre, stored, cd);
    int r = (h && h[0] != '*') ? sp_streq_ct(h, stored) : 0;
    explicit_bzero(pre, sizeof pre); explicit_bzero(cd, sizeof *cd); free(cd);
    return r;
}

int sp_hash(const unsigned char *key, const char *user, const char *pw, size_t pwlen, int cost, char *out, size_t outlen)
{
    char pre[SP_PREHASH_LEN + 1], rnd[32], salt[CRYPT_GENSALT_OUTPUT_SIZE];
    if (cost < 1 || cost > 11 || sp_prehash(key, SP_KEYLEN, user, pw, pwlen, pre)) return -1;
    if (getrandom(rnd, sizeof rnd, 0) != (ssize_t)sizeof rnd) return -1;
    if (!crypt_gensalt_rn("$y$", cost, rnd, sizeof rnd, salt, sizeof salt)) return -1;
    struct crypt_data *cd = calloc(1, sizeof *cd);
    if (!cd) return -1;
    char *h = crypt_r(pre, salt, cd);
    int r = (h && h[0] == '$' && strlen(h) < outlen) ? (strcpy(out, h), 0) : -1;
    explicit_bzero(pre, sizeof pre); explicit_bzero(cd, sizeof *cd); free(cd);
    return r;
}

int sp_hex_decode(const char *hex, unsigned char *out, size_t n)
{
    if (strlen(hex) != 2 * n) return -1;
    for (size_t i = 0; i < 2 * n; i++) if (!isxdigit((unsigned char)hex[i])) return -1;
    for (size_t i = 0; i < n; i++) { unsigned v; sscanf(hex + 2 * i, "%2x", &v); out[i] = (unsigned char)v; }
    return 0;
}

int sp_load_pepper(unsigned ver, unsigned char key[SP_KEYLEN])
{
    if (ver == 0 || ver > 1000000) return -1;
    /* no keyring lookup: KEY_SPEC_USER_KEYRING follows the caller's uid in a setuid helper (review F13); the TPM/keyring path needs its own design */
    char rel[96], path[512], line[256];
    snprintf(rel, sizeof rel, "/etc/sunshine/secure/pepper.d/v%u.key", ver);
    sp_path(path, sizeof path, rel);
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat st;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || (st.st_mode & 077) ||
        st.st_uid != (sp_root()[0] ? geteuid() : 0)) { close(fd); return -1; }   /* test builds own the fake root */
    ssize_t n = read(fd, line, sizeof line - 1);
    close(fd);
    if (n <= 0) return -1;
    line[n] = 0;
    line[strcspn(line, "\r\n")] = 0;
    int r = sp_hex_decode(line, key, SP_KEYLEN);
    explicit_bzero(line, sizeof line);
    return r;
}

int sp_account(const char *user, unsigned *ver)
{
    char path[512], line[512];
    sp_path(path, sizeof path, "/etc/sunshine/secure/accounts");
    FILE *f = fopen(path, "re");
    if (!f) return errno == ENOENT ? SP_ACC_NONE : -1;
    int res = SP_ACC_NONE;
    while (fgets(line, sizeof line, f)) {
        if (!strchr(line, '\n') && !feof(f)) { int more = 1; while (more && fgets(line, sizeof line, f)) more = !strchr(line, '\n'); continue; }   /* over-long line: skipped (a user named in it is not found, so it fails closed through pam_unix) */
        char *p = line + strspn(line, " \t");
        if (*p == '#' || *p == '\n' || !*p) continue;
        char u[256], s[32], extra[8];
        int cnt = sscanf(p, "%255s %31s %7s", u, s, extra);
        if (cnt < 1) continue;
        int mine = !strcmp(u, user);
        int pending = cnt >= 2 && !strcmp(s, "pending"), unp = cnt >= 2 && !strncmp(s, "unpepper:", 9);
        char *e = NULL; unsigned long v = cnt >= 2 ? strtoul(unp ? s + 9 : s, &e, 10) : 0;
        int bad = cnt != 2 || (!pending && (*e || v == 0 || v > 1000000));
        if (bad) { if (mine) { res = -1; break; } continue; }   /* another user's broken line must not lock everybody out (review N10) */
        if (mine) { res = pending ? SP_ACC_PENDING : unp ? SP_ACC_UNPEPPER : SP_ACC_PEPPERED; if (ver) *ver = pending ? 0 : (unsigned)v; }
    }
    fclose(f);
    return res;
}

int sp_set_account(const char *user, const char *state)
{
    char path[512], tmp[560], line[512];
    sp_path(path, sizeof path, "/etc/sunshine/secure/accounts");
    snprintf(tmp, sizeof tmp, "%s.new", path);
    FILE *in = fopen(path, "re"), *out = fopen(tmp, "we");
    if (!out) { if (in) fclose(in); return -1; }
    fchmod(fileno(out), 0600);
    int done = 0;
    while (in && fgets(line, sizeof line, in)) {
        char u[256];
        if (sscanf(line, "%255s", u) == 1 && !strcmp(u, user)) { if (state && !done) fprintf(out, "%s %s\n", user, state); done = 1; continue; }
        fputs(line, out);
    }
    if (!done && state) fprintf(out, "%s %s\n", user, state);
    if (in) fclose(in);
    int bad = fflush(out) || fsync(fileno(out)) || fclose(out);
    if (bad || rename(tmp, path)) { unlink(tmp); return -1; }
    return 0;
}

int sp_read_shadow_hash(const char *user, char *out, size_t outlen)
{
    char path[512];
    sp_path(path, sizeof path, "/etc/shadow");
    FILE *f = fopen(path, "re");
    if (!f) return -1;
    struct spwd *e; int r = -1;
    while ((e = fgetspent(f))) {
        if (!e->sp_namp || !e->sp_pwdp) continue;   /* NIS-compat "+name" lines come back with a NULL field */
        if (!strcmp(e->sp_namp, user)) { if (strlen(e->sp_pwdp) < outlen) { strcpy(out, e->sp_pwdp); r = 0; } break; }
    }
    fclose(f);
    return r;
}

int sp_rewrite_shadow(const char *user, const char *newhash)
{
    char path[512], tmp[560];
    sp_path(path, sizeof path, "/etc/shadow");
    snprintf(tmp, sizeof tmp, "%s.sunshine-new", path);
    FILE *in = fopen(path, "re");
    if (!in) return -1;
    struct stat st;
    if (fstat(fileno(in), &st)) { fclose(in); return -1; }
    unlink(tmp);                                  /* a stale file of a killed run (the caller holds the lock) */
    int fd = open(tmp, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
    FILE *out = fd >= 0 ? fdopen(fd, "w") : NULL;
    if (!out) { fclose(in); return -1; }
    struct spwd *e; int found = 0, bad = 0;
    while ((e = fgetspent(in))) {
        struct spwd c = *e;
        if (e->sp_namp && !strcmp(e->sp_namp, user)) { c.sp_pwdp = (char *)newhash; found = 1; }
        if (putspent(&c, out) < 0) bad = 1;
    }
    int rerr = ferror(in);
    fclose(in);
    if (rerr || !found || bad || fflush(out) || fchown(fd, st.st_uid, st.st_gid) || fchmod(fd, st.st_mode & 07777) || fsync(fd)) {
        fclose(out); unlink(tmp); return -1;
    }
    fclose(out);
    if (rename(tmp, path)) { unlink(tmp); return -1; }
    return 0;
}

int sp_read_cost(void)
{
    char path[512], line[32];
    sp_path(path, sizeof path, "/etc/sunshine/secure/cost");
    FILE *f = fopen(path, "re");
    int c = 8;                                    /* default if absent: tuned by `sunshine-secure tune` */
    if (f) { if (fgets(line, sizeof line, f)) c = atoi(line); fclose(f); }
    return (c >= 1 && c <= 11) ? c : 8;
}

unsigned sp_current_version(void)
{
    char path[512], line[32];
    sp_path(path, sizeof path, "/etc/sunshine/secure/pepper.d/current");
    FILE *f = fopen(path, "re");
    unsigned long v = 0;
    if (f) { if (fgets(line, sizeof line, f)) v = strtoul(line, NULL, 10); fclose(f); }
    return v > 0 && v <= 1000000 ? (unsigned)v : 0;
}

int sp_derive(const unsigned char *key, const char *domain, const char *user, char out[65])
{
    size_t dl = strlen(domain), ul = strlen(user), ml = dl + 1 + ul;
    unsigned char *m = malloc(ml), mac[32];
    unsigned int n = 0;
    if (!m || !ul) { free(m); return -1; }
    memcpy(m, domain, dl + 1); memcpy(m + dl + 1, user, ul);
    unsigned char *r = HMAC(EVP_sha256(), key, SP_KEYLEN, m, ml, mac, &n);
    free(m);
    if (!r || n != 32) return -1;
    for (int i = 0; i < 32; i++) sprintf(out + 2 * i, "%02x", mac[i]);
    explicit_bzero(mac, sizeof mac);
    return 0;
}

unsigned sp_vault_version(void)
{
    char path[512], line[32];
    sp_path(path, sizeof path, "/etc/sunshine/secure/pepper.d/vault-version");
    FILE *f = fopen(path, "re");
    unsigned long v = 0;
    if (f) { if (fgets(line, sizeof line, f)) v = strtoul(line, NULL, 10); fclose(f); }
    return v > 0 && v <= 1000000 ? (unsigned)v : 0;
}

int sp_plain_hash(const char *pw, int cost, char *out, size_t outlen)
{
    char rnd[32], salt[CRYPT_GENSALT_OUTPUT_SIZE];
    if (cost < 1 || cost > 11 || getrandom(rnd, sizeof rnd, 0) != (ssize_t)sizeof rnd) return -1;
    if (!crypt_gensalt_rn("$y$", cost, rnd, sizeof rnd, salt, sizeof salt)) return -1;
    struct crypt_data *cd = calloc(1, sizeof *cd);
    if (!cd) return -1;
    char *h = crypt_r(pw, salt, cd);
    int r = (h && h[0] == '$' && strlen(h) < outlen) ? (strcpy(out, h), 0) : -1;
    explicit_bzero(cd, sizeof *cd); free(cd);
    return r;
}
