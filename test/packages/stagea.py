# throw-away signed Stage A index, policy and keyring (a test key made here, never a Sunshine key)
import hashlib, json, os, subprocess, sys
root = sys.argv[1]; os.makedirs(root, exist_ok=True)
home = os.path.join(root, "gnupg"); os.makedirs(home, 0o700, exist_ok=True)
env = dict(os.environ, GNUPGHOME=home)
def run(*a): return subprocess.run(a, env=env, check=True, capture_output=True, text=True).stdout
run("gpg", "--batch", "--passphrase", "", "--quick-generate-key", "wsl131 throwaway <t@example.invalid>", "default", "sign", "never")
fp = [l.split(":")[9] for l in run("gpg", "--with-colons", "--list-secret-keys").splitlines() if l.startswith("fpr:")][0]
run("gpg", "--batch", "--yes", "--output", root + "/public.asc", "--armor", "--export", fp)
run("gpg", "--no-default-keyring", "--keyring", root + "/trust.kbx", "--batch", "--import", root + "/public.asc")
os.chmod(root + "/trust.kbx", 0o600)
def sign(p):
    run("gpg", "--batch", "--yes", "--detach-sign", "--local-user", fp, "--output", p + ".sig", p)
    return open(p + ".sig", "rb").read().hex()
core = root + "/core"; open(core, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(core, 0o755)
digest = hashlib.sha256(open(core, "rb").read()).hexdigest()
payload = {"format_version": 1, "repository_generation": 7, "target": {"release": "1.0-wsl131-test"},
  "bootstrap": {"minimum_protocol": 1, "privileged_channel": "polkit"}, "compatibility": {"minimum_core": "1.0.0"},
  "artifacts": {"core": {"path": "core", "sha256": digest, "signature": sign(core), "signed_by": fp}},
  "handoff": {"artifact": "core", "protocol": 1, "sha256": digest}, "key_rotations": []}
p = root + "/payload.json"
json.dump(payload, open(p, "w"), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
json.dump({"payload": payload, "signature": sign(p), "signed_by": fp}, open(root + "/index.json", "w"), sort_keys=True, separators=(",", ":"))
json.dump({"pinned_roots": [fp], "local_protocol": 1, "local_bootstrap_version": "1.0.0", "require_artifact_signatures": True,
  "allow_key_rotation": True, "required_privileged_channel": "polkit"}, open(root + "/policy.json", "w"))
