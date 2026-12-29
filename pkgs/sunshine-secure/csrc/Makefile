CC ?= gcc
CFLAGS ?= -O2
HARD = -std=gnu11 -Wall -Wextra -Wpedantic -Werror -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fPIC
LDHARD = -Wl,-z,relro,-z,now,-z,noexecstack
LIBS = -lcrypto -lcrypt
all: sunshine-pepper-chkpwd pam_sunshine_pepper.so
sunshine-pepper-chkpwd: chkpwd.c pepper.c pepper.h
	$(CC) $(CFLAGS) $(HARD) -fPIE $(LDHARD) -pie -o $@ chkpwd.c pepper.c $(LIBS)
pam_sunshine_pepper.so: pam_sunshine_pepper.c pepper.c pepper.h
	$(CC) $(CFLAGS) $(HARD) $(LDHARD) -shared -o $@ pam_sunshine_pepper.c pepper.c $(LIBS) -lpam
# test builds: paths under $SP_ROOT, helper from $SP_HELPER; never installed
test-bin: chkpwd.c pepper.c pam_sunshine_pepper.c unit.c pamtest.c
	mkdir -p t
	$(CC) -g -O1 $(HARD) -DSP_TESTING -o t/chkpwd chkpwd.c pepper.c $(LIBS)
	$(CC) -g -O1 $(HARD) -DSP_TESTING -shared -o t/pam_sunshine_pepper.so pam_sunshine_pepper.c pepper.c $(LIBS) -lpam
	$(CC) -g -O1 $(HARD) -DSP_TESTING -o t/unit unit.c pepper.c $(LIBS)
	$(CC) -g -Wall -o t/pamtest pamtest.c -lpam
# sanitizer build for the fuzz test (address + undefined behaviour), test hooks on
test-asan: chkpwd.c pepper.c unit.c
	mkdir -p t-asan
	$(CC) -g -O1 -std=gnu11 -fsanitize=address,undefined -fno-sanitize-recover=undefined -DSP_TESTING -o t-asan/chkpwd chkpwd.c pepper.c $(LIBS)
	$(CC) -g -O1 -std=gnu11 -fsanitize=address,undefined -fno-sanitize-recover=undefined -DSP_TESTING -o t-asan/unit unit.c pepper.c $(LIBS)
clean:
	rm -rf t t-asan sunshine-pepper-chkpwd pam_sunshine_pepper.so
