import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "pkgs/sunshine-starmap/install-methods.json"
FLAVORS = ROOT / "pkgs/sunshine-starmap/flavors"


def test_install_method_manifest_covers_every_flavor():
    manifest = json.loads(MANIFEST.read_text())
    flavors = {
        path.stem: json.loads(path.read_text()) for path in FLAVORS.glob("*.json")
    }

    assert manifest["schema_version"] == 1
    assert manifest["stability_levels"] == ["stable", "beta", "alpha", "preview"]
    assert manifest["default_stability"] in manifest["stability_levels"]
    assert set(manifest["suns"]) == set(flavors)

    filters = {item["id"]: item for item in manifest["filters"]}
    assert filters["online-and-offline"]["require"] == "offline"
    assert filters["online-only"]["require"] == "online-only"
    assert sum(bool(item.get("default")) for item in manifest["filters"]) == 1

    for sun, flavor in flavors.items():
        assert flavor["stability"] in manifest["stability_levels"], sun
        methods = manifest["suns"][sun]
        assert methods and set(methods) <= {"online", "offline"}, sun
        if flavor.get("network_required"):
            assert "online" in methods, sun
    assert manifest["suns"]["sirius"] == ["online"]
    assert manifest["suns"]["eirwen"] == ["online"]


def test_manifest_rejects_unknown_sun_and_method_in_fixture():
    manifest = json.loads(MANIFEST.read_text())
    known_suns = {path.stem for path in FLAVORS.glob("*.json")}
    assert "not-a-sun" not in manifest["suns"]
    assert all(
        method in {"online", "offline"}
        for methods in manifest["suns"].values()
        for method in methods
    )
    assert set(manifest["suns"]) == known_suns
