"""A package whose source is a file next to its PKGBUILD must carry that file's current sha256 (a stale sum stops the package build)."""
import hashlib, pathlib, subprocess, unittest

PKGS = pathlib.Path(__file__).resolve().parents[1] / "pkgs"


class LocalSourceSums(unittest.TestCase):
    def test_sums_match(self):
        bad = []
        for pb in sorted(PKGS.glob("*/PKGBUILD")):
            out = subprocess.run(["bash", "-c", 'source "$1" >/dev/null 2>&1; for i in "${!source[@]}"; do printf "%s\\t%s\\n" "${source[$i]}" "${sha256sums[$i]:-}"; done', "_", str(pb)],
                                 capture_output=True, text=True).stdout
            for line in out.splitlines():
                src, _, want = line.partition("\t")
                f = pb.parent / src
                if "://" in src or "::" in src or not f.is_file() or want in ("", "SKIP"):
                    continue
                if hashlib.sha256(f.read_bytes()).hexdigest() != want:
                    bad.append(f"{pb.parent.name}/{src}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
