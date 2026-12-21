"""Keep the installable collection package pinned to published artwork."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_wallpaper_package_pins_published_collection_revision():
    recipe = (ROOT / "pkgs/sunshine-art-collection/PKGBUILD").read_text()
    assert "pkgver=1.3.0" in recipe
    assert "pkgrel=1" in recipe
    assert "commit=22568dd30751289445407643e0339fd95c5cf35d" in recipe


def test_eirwen_fetcher_uses_the_same_published_art_revision():
    fetcher = (ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets").read_text()
    assert "ASSET_COMMIT=22568dd30751289445407643e0339fd95c5cf35d" in fetcher
