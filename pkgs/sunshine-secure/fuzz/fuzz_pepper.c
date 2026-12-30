/* libFuzzer harness for the pepper.c parsers (test build only, never installed).
 * Build: cd pkgs/sunshine-secure && clang -g -O1 -std=gnu11 -DSP_TESTING -Icsrc \
 *          -fsanitize=fuzzer,address,undefined -o fuzz/fuzz_pepper fuzz/fuzz_pepper.c csrc/pepper.c -lcrypto -lcrypt
 * Run:   mkdir -p /tmp/fz/root/etc/sunshine/secure/pepper.d /tmp/fz/corpus
 *        SP_ROOT=/tmp/fz/root ./fuzz/fuzz_pepper /tmp/fz/corpus -max_len=4096
 * The first input byte picks the parser, the rest is the file body (a first line "user\n" picks the name). */
/* libFuzzer harness for pepper.c file and input parsers (test build, fake root in $SP_ROOT) */
#include "pepper.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
static void put(const char *rel, const uint8_t *d, size_t n) {
    char p[512]; snprintf(p, sizeof p, "%s%s", getenv("SP_ROOT"), rel);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0600); if (fd < 0) abort();
    if (write(fd, d, n) != (ssize_t)n) abort();
    close(fd);
}
int LLVMFuzzerTestOneInput(const uint8_t *d, size_t n) {
    if (n < 2) return 0;
    int sel = d[0] % 7; d++; n--;
    char *s = malloc(n + 1); memcpy(s, d, n); s[n] = 0;
    unsigned char k[SP_KEYLEN] = {0}; unsigned v = 0; char out[64], hash[256];
    char *nl = strchr(s, '\n'); char user[300]; snprintf(user, sizeof user, "%.*s", nl ? (int)(nl - s) : 4, nl ? s : "root");
    const uint8_t *body = nl ? (const uint8_t *)nl + 1 : d; size_t bl = nl ? n - (size_t)(nl + 1 - s) : n;
    switch (sel) {
    case 0: put("/etc/sunshine/secure/accounts", body, bl); sp_account(user, &v); break;
    case 1: put("/etc/sunshine/secure/accounts", body, bl); sp_set_account(user, "1"); sp_account(user, &v); break;
    case 2: put("/etc/shadow", body, bl); sp_read_shadow_hash(user, hash, sizeof hash); break;
    case 3: put("/etc/shadow", body, bl); sp_rewrite_shadow(user, "$y$x"); break;
    case 4: put("/etc/sunshine/secure/pepper.d/v1.key", body, bl); sp_load_pepper(1, k); break;
    case 5: put("/etc/sunshine/secure/pepper.d/current", body, bl); put("/etc/sunshine/secure/pepper.d/vault-version", body, bl);
            put("/etc/sunshine/secure/cost", body, bl); sp_current_version(); sp_vault_version(); sp_read_cost(); break;
    case 6: sp_prehash(k, SP_KEYLEN, user, (const char *)body, bl, out); sp_hex_decode(s, k, SP_KEYLEN); break;
    }
    free(s); return 0;
}
