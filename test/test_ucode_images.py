import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOL = ROOT / "overlay/system/usr/local/bin/sunshine-ucode-images"


def test_missing_images_are_built_from_the_firmware_and_existing_ones_kept(tmp_path):
    (tmp_path / "usr/lib/firmware/amd-ucode").mkdir(parents=True)
    (tmp_path / "usr/lib/firmware/intel-ucode").mkdir(parents=True)
    (tmp_path / "usr/lib/firmware/amd-ucode/microcode_amd.bin").write_bytes(b"amd")
    (tmp_path / "usr/lib/firmware/intel-ucode/06-03-02").write_bytes(b"intel")
    (tmp_path / "boot").mkdir()
    (tmp_path / "boot/intel-ucode.img").write_bytes(b"mine")
    subprocess.run(["bash", str(TOOL), str(tmp_path)], check=True, capture_output=True)
    listing = subprocess.run(["bsdtar", "-tf", str(tmp_path / "boot/amd-ucode.img")], capture_output=True, text=True, check=True).stdout
    assert "kernel/x86/microcode/AuthenticAMD.bin" in listing
    assert (tmp_path / "boot/intel-ucode.img").read_bytes() == b"mine"
