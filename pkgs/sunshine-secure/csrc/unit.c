/* test driver for pepper.c (test build only) */
#include "pepper.h"
#include <crypt.h>
#include <openssl/hmac.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>

static int key_of(const char *hex, unsigned char *k) { return sp_hex_decode(hex, k, SP_KEYLEN); }

static int kat(void)
{   /* RFC 4231 test cases 1 and 2: proves the linked HMAC-SHA-256 is the standard one */
    unsigned char mac[32]; unsigned n; char hex[65];
    unsigned char k1[20]; memset(k1, 0x0b, 20);
    HMAC(EVP_sha256(), k1, 20, (const unsigned char *)"Hi There", 8, mac, &n);
    for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", mac[i]);
    if (strcmp(hex, "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7")) return 1;
    HMAC(EVP_sha256(), "Jefe", 4, (const unsigned char *)"what do ya want for nothing?", 28, mac, &n);
    for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", mac[i]);
    return strcmp(hex, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843") ? 1 : 0;
}

int main(int argc, char **argv)
{
    unsigned char k[SP_KEYLEN]; char out[512];
    if (argc == 2 && !strcmp(argv[1], "kat")) return kat();
    if (argc == 2 && !strcmp(argv[1], "ctnull")) return sp_streq_ct("", "") == 1 ? 0 : 1;
    if (argc == 4 && !strcmp(argv[1], "ct")) return sp_streq_ct(argv[2], argv[3]) ? 0 : 1;
    if (argc == 5 && !strcmp(argv[1], "plain")) {   /* an ordinary (unpeppered) yescrypt hash: for migration tests */
        char rnd[32], salt[CRYPT_GENSALT_OUTPUT_SIZE]; struct crypt_data *cd = calloc(1, sizeof *cd);
        memset(rnd, 7, sizeof rnd);
        if (!crypt_gensalt_rn("$y$", atoi(argv[4]), rnd, sizeof rnd, salt, sizeof salt)) return 2;
        puts(crypt_r(argv[3], salt, cd)); return 0; }
    if (argc >= 5 && key_of(argv[2], k)) return 9;
    if (argc == 5 && !strcmp(argv[1], "prehash")) {
        if (sp_prehash(k, SP_KEYLEN, argv[3], argv[4], strlen(argv[4]), out)) return 2;
        puts(out); return 0;
    }
    if (argc == 6 && !strcmp(argv[1], "hash")) {
        if (sp_hash(k, argv[3], argv[4], strlen(argv[4]), atoi(argv[5]), out, sizeof out)) return 2;
        puts(out); return 0;
    }
    if (argc == 6 && !strcmp(argv[1], "verify")) return sp_verify(k, argv[3], argv[4], strlen(argv[4]), argv[5]) == 1 ? 0 : 1;
    if (argc == 3 && !strcmp(argv[1], "shadowhash")) {   /* the stored hash of a user in $SP_ROOT/etc/shadow: 0 + hash, or 1 */
        if (sp_read_shadow_hash(argv[2], out, sizeof out)) return 1;
        puts(out); return 0; }
    if (argc == 4 && !strcmp(argv[1], "plainverify")) {
        struct crypt_data *cd = calloc(1, sizeof *cd);
        char *h = crypt_r(argv[3], argv[2], cd);
        return h && sp_streq_ct(h, argv[2]) ? 0 : 1; }
    if (argc == 2 && !strcmp(argv[1], "ctbench")) {   /* median ns of sp_streq_ct, difference at the first vs the last byte of 64 */
        char a[65], b1[65], b2[65]; memset(a, 'x', 64); a[64] = 0; memcpy(b1, a, 65); memcpy(b2, a, 65); b1[0] = 'y'; b2[63] = 'y';
        double res[2][9];
        for (int r = 0; r < 9; r++) for (int w = 0; w < 2; w++) {
            struct timespec t0, t1; volatile int sink = 0;
            clock_gettime(CLOCK_MONOTONIC, &t0);
            for (int i = 0; i < 300000; i++) sink += sp_streq_ct(a, w ? b2 : b1);
            clock_gettime(CLOCK_MONOTONIC, &t1);
            res[w][r] = (double)((t1.tv_sec - t0.tv_sec) * 1000000000L + (t1.tv_nsec - t0.tv_nsec)) / 300000; (void)sink; }
        for (int w = 0; w < 2; w++) { for (int i = 0; i < 9; i++) for (int j = i + 1; j < 9; j++) if (res[w][j] < res[w][i]) { double t = res[w][i]; res[w][i] = res[w][j]; res[w][j] = t; } }
        printf("%.2f %.2f\n", res[0][4], res[1][4]); return 0; }
    if (argc == 3 && !strcmp(argv[1], "shortkey")) { /* a key of the wrong length must be refused */
        return sp_prehash((const unsigned char *)argv[2], strlen(argv[2]), "u", "p", 1, out) == 0 ? 1 : 0; }
    return 64;
}
