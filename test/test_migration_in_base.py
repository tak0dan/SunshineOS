"""sunshine-migration ships inside sunshine-base (like sunshine-modules-cleanup) and its custom suns are listed by sunshine-flavor."""
import json
import os
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parent.parent
PKG = (R / "pkgs/sunshine-base/PKGBUILD").read_text()


def field(name):
    return re.search(rf"^{name}=\((.*?)\)", PKG, re.M | re.S).group(1)


def test_base_carries_the_migration_tool_and_pulls_the_transitional_package():
    # the standalone package is folded into base; an empty transitional sunshine-migration>=0.2.0 stays as a
    # dependency so an old updater's targeted `pacman -S sunshine-base` upgrades it instead of hitting a conflict
    for f in ("provides", "conflicts", "replaces"):
        assert "sunshine-migration" not in field(f), f
    assert "sunshine-migration>=0.2.0" in field("depends")
    assert (R / "pkgs/sunshine-migration/PKGBUILD").is_file()
    assert "sunshine-migration" not in (R / "profile/packages.x86_64").read_text().split()


def test_stage_base_installs_the_tool():
    s = (R / "tools/stage-base.sh").read_text()
    for part in ("usr/bin/sunshine-migration", "usr/lib/sunshine-migration/sunshine_migration", "usr/share/sunshine/migration/combinations.json"):
        assert part in s
    for f in ("bin/sunshine-migration", "data/combinations.json", "lib/sunshine_migration/engine.py"):
        assert (R / "pkgs/sunshine-base/migration" / f).is_file()


def test_flavor_lists_a_registered_custom_sun(tmp_path):
    (tmp_path / "custom.json").write_text(json.dumps({"id": "custom", "name": "Aurora", "available": True, "stability": "preview", "custom": True,
                                                       "packages": ["git"], "features": ["A", "B"], "inherited_from": {"a": "sol"}}))
    env = {**os.environ, "SUNSHINE_FLAVORS": str(R / "pkgs/sunshine-starmap/flavors"), "SUNSHINE_FLAVORS_EXTRA": str(tmp_path)}
    out = subprocess.run([sys.executable, str(R / "pkgs/sunshine-starmap/bin/sunshine-flavor"), "list"], capture_output=True, text=True, env=env).stdout
    assert out.count("Aurora") == 1, out
    (tmp_path / "custom.json").write_text(json.dumps({"id": "sol", "name": "Fake", "available": True}))
    out = subprocess.run([sys.executable, str(R / "pkgs/sunshine-starmap/bin/sunshine-flavor"), "list"], capture_output=True, text=True, env=env).stdout
    assert "Fake" not in out
