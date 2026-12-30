"""A Debian-style command typed on Sunshine OS gets a hint toward uni / sunshine-update, other unknown commands stay plain."""
import pathlib, subprocess, unittest

RC = pathlib.Path(__file__).resolve().parent.parent / "overlay/skel/.bashrc"


def run(line):
    p = subprocess.run(["bash", "-c", f"source <(sed -n '/^command_not_found_handle/,/^}}/p' {RC}); {line}; echo rc=$?"], capture_output=True, text=True)
    return p.stderr + p.stdout


class Hint(unittest.TestCase):
    def test_apt_verbs(self):
        self.assertIn("uni install vlc gimp", run("command_not_found_handle apt install vlc gimp"))
        self.assertIn("uni remove vlc", run("command_not_found_handle apt-get remove vlc"))
        self.assertIn("sunshine-update", run("command_not_found_handle apt upgrade"))
        self.assertIn("uni search htop", run("command_not_found_handle apt search htop"))

    def test_others(self):
        self.assertIn(".deb", run("command_not_found_handle dpkg -i x.deb"))
        self.assertIn("PPAs", run("command_not_found_handle add-apt-repository ppa:a/b"))
        out = run("command_not_found_handle nosuchtool")
        self.assertIn("nosuchtool: command not found", out)
        self.assertIn("rc=127", out)


if __name__ == "__main__":
    unittest.main()
