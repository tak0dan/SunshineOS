/* sunshine-secure: pepper pre-hash and verification (no PAM here, so it can be unit-tested). */
#ifndef SP_PEPPER_H
#define SP_PEPPER_H
#include <stddef.h>
#include <stdint.h>

#define SP_KEYLEN 32
#define SP_PREHASH_LEN 43            /* base64url of 32 bytes, no padding */
#define SP_PW_MAX 4096

#ifdef SP_TESTING
const char *sp_root(void);           /* test builds: prefix from $SP_ROOT */
#else
#define sp_root() ""
#endif

/* HMAC-SHA-256(pepper, "sunshine-pepper-v1\0" user "\0" password), base64url, NUL-terminated. 0 on success. */
int sp_prehash(const unsigned char *key, size_t klen, const char *user, const char *pw, size_t pwlen,
               char out[SP_PREHASH_LEN + 1]);
/* constant-time equality of two strings of any length (length difference is not secret here: hash strings). */
int sp_streq_ct(const char *a, const char *b);
/* 1 = pepper+password match the shadow hash, 0 = no, -1 = error. */
int sp_verify(const unsigned char *key, const char *user, const char *pw, size_t pwlen, const char *stored);
/* new yescrypt string for the prehash, cost 1..11. Returns 0 and fills out. */
int sp_hash(const unsigned char *key, const char *user, const char *pw, size_t pwlen, int cost, char *out, size_t outlen);

/* pepper storage: kernel keyring "sunshine:pepper:v<N>" first, then <secure dir>/pepper.d/v<N>.key (64 hex, root, no group/other access). */
int sp_load_pepper(unsigned ver, unsigned char key[SP_KEYLEN]);
int sp_hex_decode(const char *hex, unsigned char *out, size_t n);

/* accounts file: "<user> <version|pending>" per line. */
#define SP_ACC_NONE 0       /* not listed */
#define SP_ACC_PEPPERED 1
#define SP_ACC_PENDING 2
#define SP_ACC_UNPEPPER 3   /* "unpepper:<version>": the next successful login stores a plain hash again (sunshine-secure disable) */
int sp_account(const char *user, unsigned *ver);   /* returns SP_ACC_* or -1 on a malformed file */
int sp_set_account(const char *user, const char *state);   /* rewrite atomically; caller holds the lock */

int sp_rewrite_shadow(const char *user, const char *newhash);
int sp_read_shadow_hash(const char *user, char *out, size_t outlen);
int sp_read_cost(void);
unsigned sp_current_version(void);
/* hex(HMAC-SHA-256(key, domain "\0" user)): derived secrets for other layers (the vault); never the pepper itself */
int sp_derive(const unsigned char *key, const char *domain, const char *user, char out[65]);
unsigned sp_vault_version(void);     /* pepper version the vault secret derives from (pepper.d/vault-version), 0 if absent */
int sp_plain_hash(const char *pw, int cost, char *out, size_t outlen);   /* pepper.d/current, 0 if absent */
void sp_path(char *buf, size_t n, const char *rel);
#endif
