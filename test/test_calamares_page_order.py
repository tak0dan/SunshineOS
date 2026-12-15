from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_starmap_immediately_follows_users_and_precedes_native_app_selection():
    settings = (ROOT / "profile/airootfs/etc/calamares/settings.conf").read_text()
    shown = settings.split("- show:\n", 1)[1].split("- exec:\n", 1)[0]
    pages = [line.strip()[2:] for line in shown.splitlines() if line.strip().startswith("- ")]
    assert pages.index("sunshinestars") == pages.index("users") + 1
    assert pages.index("sunshineappsview") == pages.index("sunshinestars") + 1
    assert "netinstall" not in pages
