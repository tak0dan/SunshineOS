"""The clean ISO builder must authenticate its own package signer before use."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "build.sh").read_text()


def test_builder_bootstraps_only_the_full_pinned_sunshine_signer():
    assert "sunshine_key_fpr=D529E172B85954614BE625CDA74372511A583EBA" in BUILD
    assert 'usr/share/pacman/keyrings/sunshine-2026.gpg' in BUILD
    assert 'grep -Fqx "fpr:::::::::$sunshine_key_fpr:"' in BUILD


def test_builder_locally_trusts_the_pinned_key_before_prefetch_and_pacstrap():
    bootstrap = BUILD.index('pacman-key --add "$sunshine_key_tmp/sunshine-2026.gpg"')
    local_sign = BUILD.index('pacman-key --lsign-key "$sunshine_key_fpr"')
    prefetch = BUILD.index("bash /tools/prefetch.sh")
    mkarchiso = BUILD.index("mkarchiso -v")
    assert bootstrap < local_sign < prefetch < mkarchiso


def test_builder_fails_closed_if_key_archive_is_missing_or_does_not_match():
    missing = BUILD.index('the signed Sunshine keyring package is missing')
    mismatch = BUILD.index('the Sunshine keyring does not contain its pinned signer')
    fail = BUILD.index('the pinned Sunshine package signer could not be trusted')
    assert missing < mismatch < fail
