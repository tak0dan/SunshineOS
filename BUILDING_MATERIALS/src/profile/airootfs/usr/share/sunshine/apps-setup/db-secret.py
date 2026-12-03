#!/usr/bin/env python3
"""The password of the MariaDB account. The password itself is never stored, logged or passed as an argument: only its
mysql_native_password hash (what MariaDB keeps itself, and what MySQL Workbench can log in against) is written, to a root-only
file that lives only until the account exists.

db-secret.py ask FILE     ask twice on the terminal and write the hash to FILE; exit 75 when there is nobody to ask
"""
import getpass
import hashlib
import os
import signal
import sys

WAIT = 75                                     # "try again later"


def native_hash(password):
    return "*" + hashlib.sha1(hashlib.sha1(password.encode()).digest()).hexdigest().upper()


def store(path, value):
    folder = os.path.dirname(path)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    os.chmod(folder, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(value + "\n")


def ask(prompt=getpass.getpass, say=lambda text: None):
    for _ in range(3):
        first = prompt("Password for your MariaDB database account: ")
        if not first:
            say("The password cannot be empty.")
        elif prompt("Repeat it: ") != first:
            say("The two passwords differ.")
        else:
            return first
    return None


def main(argv):
    if len(argv) != 2 or argv[0] != "ask":
        print(__doc__)
        return 2
    try:
        tty = open("/dev/tty", "w")            # no controlling terminal (boot service, graphical store): never read from stdin
    except OSError:
        return WAIT

    def give_up(*_):
        raise TimeoutError
    signal.signal(signal.SIGALRM, give_up)
    signal.alarm(180)                          # an update left alone must not wait for ever
    try:
        password = ask(say=lambda text: print(text, file=tty, flush=True))
    except (TimeoutError, EOFError, KeyboardInterrupt, OSError):
        return WAIT
    finally:
        signal.alarm(0)
    if password is None:
        return WAIT
    store(argv[1], native_hash(password))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
