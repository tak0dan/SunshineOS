import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_tree_carries_the_starmap_files_the_installer_needs(tmp_path):
    """s2-10/11: the dev-loop tree had no flavors, so a Sun newer than the ISO was 'unknown or unreleased' in the live installer."""
    tree = tmp_path / "tree"
    subprocess.run(["bash", str(ROOT / "test/devloop.sh"), "tree", str(tree)], check=True, capture_output=True, timeout=300)
    assert (tree / "usr/bin/sunshine-flavor").stat().st_mode & 0o111
    for sun in ("ferruginea", "sangvinius", "sol"):
        assert (tree / f"usr/share/sunshine/flavors/{sun}.json").is_file()
    assert (tree / "usr/share/sunshine/install-methods.json").is_file()
