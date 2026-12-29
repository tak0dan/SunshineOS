import importlib.util
import itertools
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("install_matrix_generator", ROOT / "test/generate_install_matrix.py")
GEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GEN)


def test_seeded_randomized_matrix_is_reproducible_valid_and_covers_each_sun_and_moon():
    rows = GEN.generate()
    assert rows == GEN.generate()
    assert len(rows) == 400
    assert {row["sun"] for row in rows} == set(GEN.OPTIONS["sun"])
    assert {row["moons"] for row in rows if row["sun"] == "betelgeuse"} >= set(GEN.MOONS)
    assert all(any(row["moons"] == moons and row["expected"] == "success" and row["disk_size"] == "80"
                    for row in rows if row["sun"] == "betelgeuse") for moons in GEN.MOONS)


def test_priorus_is_covered_as_an_arch_sun_without_moons():
    rows = GEN.generate()
    assert any(row["sun"] == "priorus" and row["expected"] == "success" for row in rows)
    assert all(row["moons"] == "none" for row in rows if row["sun"] == "priorus")
    for row in rows:
        assert GEN.validate(row) is row


def test_ferruginea_is_a_text_installable_arch_sun_with_its_full_cross_product():
    rows = GEN.generate()
    assert any(r["sun"] == "ferruginea" and r["expected"] == "success" for r in rows)
    assert {r["reason"] for r in rows if r["sun"] == "ferruginea" and r["expected"] == "failure"} == {"empty-password", "disk-too-small"}
    assert "ferruginea" in GEN.INSTALLABLE
    maximal = [r for r in GEN.maximal() if r["sun"] == "ferruginea"]
    assert {(r["firmware"], r["filesystem"]) for r in maximal if r["expected"] == "success"} == {("uefi", "btrfs"), ("bios", "ext4"), ("uefi", "ext4"), ("bios", "btrfs")}
    assert any(r["encryption"] == "on" and r["expected"] == "success" for r in maximal)
    assert any(r["password"] == "empty" for r in maximal) and any(r["disk_size"] == "20" for r in maximal)


def test_sangvinius_is_a_text_installable_child_of_ferruginea_with_its_full_cross_product():
    rows = GEN.generate()
    assert any(r["sun"] == "sangvinius" and r["expected"] == "success" for r in rows)
    assert {r["reason"] for r in rows if r["sun"] == "sangvinius" and r["expected"] == "failure"} == {"empty-password", "disk-too-small"}
    assert "sangvinius" in GEN.INSTALLABLE
    maximal = [r for r in GEN.maximal() if r["sun"] == "sangvinius"]
    assert {(r["firmware"], r["filesystem"]) for r in maximal if r["expected"] == "success"} == {("uefi", "btrfs"), ("bios", "ext4"), ("uefi", "ext4"), ("bios", "btrfs")}
    assert any(r["encryption"] == "on" and r["expected"] == "success" for r in maximal)
    assert any(r["password"] == "empty" for r in maximal) and any(r["disk_size"] == "20" for r in maximal)


def test_pairwise_options_are_covered_and_random_tail_keeps_valid_constraints():
    rows = GEN.generate()
    for left, right in itertools.combinations(GEN.OPTIONS, 2):
        covered = {(row[left], row[right]) for row in rows}
        expected = set(itertools.product(GEN.OPTIONS[left], GEN.OPTIONS[right]))
        assert covered >= expected, (left, right, expected - covered)
    assert all(row["moons"] == "none" for row in rows if row["sun"] != "betelgeuse")
    assert any(row["password"] == "empty" for row in rows)
    assert any(row["firmware"] == "bios" and row["filesystem"] == "ext4" for row in rows)
    assert all(row["expected"] == ("failure" if row["password"] == "empty" or
                                   row["sun"] in ("temple", "asmodeus", "eirwen") or
                                   (row["sun"] == "midra" and row["encryption"] == "on") or
                                   row["disk_size"] == "20" or
                                   (row["disk_size"] == "40" and row["filesystem"] == "ext4" and
                                    row["sun"] == "betelgeuse" and row["moons"] == GEN.MOONS[-1])
                                   else "success") for row in rows)
    assert {row["reason"] for row in rows if row["expected"] == "failure"} >= {
        "empty-password", "disk-too-small", "selected-packages-too-large", "calamares-only", "midra-encryption",
    }


def test_each_sun_covers_every_pair_of_install_settings():
    rows = GEN.generate()
    settings = {name: values for name, values in GEN.OPTIONS.items() if name != "sun"}
    for sun in GEN.OPTIONS["sun"]:
        scoped = [row for row in rows if row["sun"] == sun]
        for left, right in itertools.combinations(settings, 2):
            covered = {(row[left], row[right]) for row in scoped}
            expected = set(itertools.product(settings[left], settings[right]))
            assert covered >= expected, (sun, left, right, expected - covered)


@pytest.mark.parametrize("patch", [
    {"sun": "sirius", "moons": "luna"},
    {"sun": "sol", "moons": "none", "swap": "nonsense"},
    {"sun": "sol", "moons": "unknown"},
    {"sun": "sol", "swap": "partition"},
    {"sun": "sol", "filesystem": "btrfs; touch /tmp/pwned"},
])
def test_generator_rejects_invalid_and_unsafe_case_values(patch):
    row = {name: values[0] for name, values in GEN.OPTIONS.items()}
    row["moons"] = "none"
    row.update(patch)
    with pytest.raises(ValueError):
        GEN.validate(row)


@pytest.mark.parametrize("swap", ["none", "zram", "file"])
def test_20_gib_is_always_a_negative_disk_size_edge_case(swap):
    row = {name: values[0] for name, values in GEN.OPTIONS.items()}
    row.update(disk_size="20", swap=swap, password="short", moons="none")
    assert GEN.validate(row)["expected"] == "failure"
    assert row["reason"] == "disk-too-small"


def test_40_gib_without_swap_is_a_valid_positive_disk_size():
    row = {name: values[0] for name, values in GEN.OPTIONS.items()}
    row.update(disk_size="40", swap="none", password="short", moons="none")
    assert GEN.validate(row)["expected"] == "success"


def test_40_gib_ext4_with_every_moon_is_a_negative_package_size_boundary():
    row = {name: values[0] for name, values in GEN.OPTIONS.items()}
    row.update(sun="betelgeuse", moons=GEN.MOONS[-1], disk_size="40", filesystem="ext4", password="long")
    assert GEN.validate(row)["expected"] == "failure"
    assert row["reason"] == "selected-packages-too-large"


def test_maximal_matrix_is_ordered_deduplicated_and_valid():
    rows = GEN.maximal()
    assert rows == GEN.maximal()
    keys = [tuple(r[n] for n in (*GEN.OPTIONS, "moons")) for r in rows]
    assert len(keys) == len(set(keys))
    assert [r["tier"] for r in rows] == sorted(r["tier"] for r in rows)
    first = rows[0]
    assert (first["sun"], first["firmware"], first["filesystem"]) == ("sol", "bios", "ext4")
    assert {"priorus", "midra"} <= {r["sun"] for r in rows if r["expected"] == "success"}
    assert {r["reason"] for r in rows if r["expected"] == "failure"} >= {"empty-password", "disk-too-small", "midra-encryption", "calamares-only"}
    assert all(r["tier"] <= 3 or r["tier"] > 3 for r in rows) and max(r["tier"] for r in rows) == 6
    assert all(GEN.validate(dict(r)) for r in rows)
