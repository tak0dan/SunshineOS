"""Run one engine command on a fake system in its own process (used to cut it off with SUNSHINE_STATE_CRASH)."""
import sys

import fake

root, command = sys.argv[1], sys.argv[2]
ctx = fake.context(root)
if command == "apply":
    fake.engine.apply(ctx, sys.argv[3], log=lambda *_: None, now=fake.NOW)
elif command == "rollback":
    fake.engine.rollback(ctx, log=lambda *_: None)
else:
    fake.engine.resume(ctx, log=lambda *_: None)
