"""The splash player has no tool mode any more: the tools draw the braille sun from ui.sh."""
import unittest
from pathlib import Path

PLAY = (Path(__file__).resolve().parents[1] / "profile" / "airootfs" / "usr" / "share"
        / "sunshine" / "logo-anim" / "play.py")


class SplashPlayerTests(unittest.TestCase):
    def test_old_ui_sh_cannot_start_the_endless_player(self):
        # an older ui.sh runs play.py only if it mentions this flag; without tool mode it would loop until a key is pressed
        self.assertNotIn("--tool", PLAY.read_text())

    def test_player_compiles(self):
        compile(PLAY.read_text(), str(PLAY), "exec")


if __name__ == "__main__":
    unittest.main()
