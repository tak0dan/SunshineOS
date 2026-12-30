"""persona_run: persona files parse, model output is checked against the explicit action space, OCR tsv becomes labelled lines."""
import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import persona_run as P

ITEMS = [{"id": 1, "text": "Start", "x": 10, "y": 10}, {"id": 2, "text": "Store", "x": 50, "y": 60}]
USER = {"name": "x", "shell": False, "sudo": False, "body": "", "goals": {}}
SHELL = dict(USER, shell=True)


class Personas(unittest.TestCase):
    def test_every_shipped_persona_parses(self):
        files = sorted(P.PERSONAS.glob("*.md"))
        self.assertGreaterEqual(len(files), 6)
        for f in files:
            p = P.parse_persona(f.read_text())
            self.assertTrue(p["goals"] and p["body"], f.name)

    def test_goal_check_command_and_sudo(self):
        p = P.parse_persona("name: a\nsudo: yes\ngoal: g :: install it :: x|y :: pacman -Q vlc && true\ngoal: h :: look :: z\nbody")
        self.assertEqual(p["goals"]["g"], ("install it", "x|y", "pacman -Q vlc && true"))
        self.assertEqual(p["goals"]["h"], ("look", "z", None))
        self.assertTrue(p["sudo"] and not p["shell"])

    def test_missing_goal_rejected(self):
        with self.assertRaises(ValueError):
            P.parse_persona("name: a\nhello")

    def test_bad_regex_rejected(self):
        with self.assertRaises(Exception):
            P.parse_persona("name: a\ngoal: g :: t :: (unclosed")


class Actions(unittest.TestCase):
    def ok(self, raw, persona=USER):
        return P.parse_action(raw, ITEMS, persona)

    def bad(self, raw, persona=USER):
        with self.assertRaises(ValueError):
            P.parse_action(raw, ITEMS, persona)

    def test_valid(self):
        self.assertEqual(self.ok('noise {"action":"click","id":2,"thought":"t"} tail')["target"]["text"], "Store")
        self.assertEqual(self.ok('{"action":"type","text":"discord\\n"}')["text"], "discord\n")
        self.assertEqual(self.ok('{"action":"key","key":"super"}')["key"], "super")
        self.assertEqual(self.ok('{"action":"wait"}')["seconds"], 3)
        self.assertEqual(self.ok('```json\n{"action":"give_up","reason":"scary"}\n```')["reason"], "scary")

    def test_rejected(self):
        self.bad("I would click the store")
        self.bad('{"action":"click","id":99}')
        self.bad('{"action":"click","id":"2"}')
        self.bad('{"action":"click","id":true}')
        self.bad('{"action":"key","key":"ctrl_alt_delete"}')
        self.bad('{"action":"type","text":""}')
        self.bad('{"action":"type","text":"é"}')
        self.bad('{"action":"type","text":"' + "a" * 201 + '"}')
        self.bad('{"action":"wait","seconds":99}')
        self.bad('{"action":"scroll","direction":"left"}')
        self.bad('{"action":"rm -rf /"}')
        self.bad('[1,2]')
        self.bad('{"action":"shell","cmd":"id"}')   # persona without terminal

    def test_shell_only_for_terminal_people(self):
        self.assertEqual(self.ok('{"action":"shell","cmd":"git --version"}', SHELL)["cmd"], "git --version")
        self.bad('{"action":"shell","cmd":"a\\nb"}', SHELL)

    def test_long_notes_truncated(self):
        self.assertEqual(len(self.ok('{"action":"done","thought":"' + "x" * 999 + '"}')["thought"]), 300)


class Observation(unittest.TestCase):
    TSV = "level\tpage\tblock\tpar\tline\tword\tleft\ttop\twidth\theight\tconf\ttext\n" + "\n".join([
        "5\t1\t1\t1\t1\t1\t100\t100\t40\t20\t90\tFind",
        "5\t1\t1\t1\t1\t2\t150\t100\t60\t20\t90\tstore",
        "5\t1\t2\t1\t1\t1\t100\t300\t40\t20\t10\tjunk",
        "5\t1\t3\t1\t1\t1\t100\t500\t40\t20\t95\t|||"])

    def test_tsv_lines(self):
        items = P.parse_tsv(self.TSV)
        self.assertEqual([(i["id"], i["text"]) for i in items], [(1, "Find store")])
        self.assertEqual((items[0]["x"], items[0]["y"]), (155, 110))

    def test_hash_ignores_numbers(self):
        a, b = [{"text": "Clock 12:01"}], [{"text": "Clock 12:02"}]
        self.assertEqual(P.text_hash(a), P.text_hash(b))
        self.assertNotEqual(P.text_hash(a), P.text_hash([{"text": "Other"}]))


if __name__ == "__main__":
    unittest.main()
