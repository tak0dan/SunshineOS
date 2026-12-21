import importlib.util
import importlib.machinery
from pathlib import Path
import tempfile
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "pkgs/sunshine-starmap/bin/sunshine-flavor"
SPEC = importlib.util.spec_from_loader("sunshine_flavor", importlib.machinery.SourceFileLoader("sunshine_flavor", str(PATH)))
flavor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flavor)


def _apply(app_ids):
    selected = []
    definition = {
        "sol": {"id": "sol", "name": "Sol", "available": True,
                "packages": [], "apps": ["blackarch"]}
    }
    with tempfile.TemporaryDirectory() as target, \
         mock.patch.object(flavor, "flavors", return_value=definition), \
         mock.patch.object(flavor, "chosen_moons", return_value=[]), \
         mock.patch.object(flavor, "chosen_options", return_value=[]), \
         mock.patch.object(flavor, "catalogue_apps", return_value={"blackarch": {}, "firefox": {}}), \
         mock.patch.object(flavor, "queue_apps", side_effect=lambda root, ids, catalogue: selected.extend(ids) or []), \
         mock.patch.object(flavor, "keep_visuals"):
        flavor.apply("sol", target, False, app_ids=app_ids)
    return selected


def test_installer_override_uses_only_ticked_sun_and_desktop_bundles():
    assert _apply(["firefox"]) == ["firefox"]


def test_manual_flavor_apply_keeps_sun_defaults_without_override():
    assert _apply(None) == ["blackarch"]


def test_override_rejects_an_app_missing_from_catalogue():
    with tempfile.TemporaryDirectory() as target, \
         mock.patch.object(flavor, "flavors", return_value={
        "sol": {"id": "sol", "name": "Sol", "available": True,
                "packages": [], "apps": []}
    }), mock.patch.object(flavor, "chosen_moons", return_value=[]), \
         mock.patch.object(flavor, "chosen_options", return_value=[]), \
         mock.patch.object(flavor, "catalogue_apps", return_value={}):
        try:
            flavor.apply("sol", target, False, app_ids=["unknown-app"])
        except SystemExit as error:
            assert "unknown selected app" in str(error)
        else:
            raise AssertionError("unknown selected app was accepted")
