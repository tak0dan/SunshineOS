"""`sunshine-migration compose`: opens the compose screen: the window (Qt) in a graphical session, the terminal screen otherwise."""
import os
import shutil
import sys

from . import compose_model as cm
from . import engine as E


def gui_command():
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (os.path.join(here, "..", "..", "bin", "sunshine-compose-gui"), shutil.which("sunshine-compose-gui") or ""):
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def run(ctx, args):
    gui = gui_command()
    mode = "gui" if args.gui else "tui" if args.tui else cm.session_kind()
    if mode == "gui":
        try:
            import PyQt6  # noqa: F401
        except ImportError:
            gui = None
        if gui:
            env = dict(os.environ)
            if ctx.root != "/":
                env["SUNSHINE_MIGRATION_ROOT"] = ctx.root
            os.execve(gui, [gui], env)
        if args.gui:
            raise E.Refuse("the compose window needs PyQt6 and sunshine-compose-gui; use --tui")
    if not sys.stdin.isatty() and not os.environ.get("SUNSHINE_COMPOSE_SCRIPTED"):
        raise E.Refuse("no graphical session and no terminal: give --features (see: sunshine-migration features)")
    from . import compose_tui
    return compose_tui.run(cm.Backend(root=None if ctx.root == "/" else ctx.root))
