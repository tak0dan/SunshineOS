"""Keep the installable collection package pinned to published artwork."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_wallpaper_package_pins_published_collection_revision():
    recipe = (ROOT / "pkgs/sunshine-art-collection/PKGBUILD").read_text()
    assert "pkgver=1.2.0" in recipe
    assert "pkgrel=3" in recipe
    assert "commit=d7b1d7970e3378314b2b21f2e1cce251f5d63df2" in recipe


def test_eirwen_fetcher_uses_the_same_published_art_revision():
    fetcher = (ROOT / "profile/airootfs/usr/local/bin/sunshine-fetch-eirwen-assets").read_text()
    assert "ASSET_COMMIT=d7b1d7970e3378314b2b21f2e1cce251f5d63df2" in fetcher
