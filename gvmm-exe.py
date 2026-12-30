#!/usr/bin/env python3
"""Run Graphviz mindmap tools from pyenv or a standalone bundle."""

import argparse
import os
import subprocess
import sys


DEFAULT_PYENV_ROOT = os.path.expanduser("~/.pyenv")
DEFAULT_PYENV_ENV = "graphviz-mindmaps"
SUPPORTED_COMMANDS = (
    "gvmm",
    "create-mm",
    "create-mindmap",
    "create-montage",
    "copy-mm",
    "move-mm",
    "target-make",
    "montage",
    "montage-title",
    "cache-prune",
    "cache-stats",
)


def build_parser() -> argparse.ArgumentParser:
    frozen = getattr(sys, "frozen", False)
    parser = argparse.ArgumentParser(
        prog="gvmm-exe.py",
        description=("Run a bundled graphviz-mindmaps tool." if frozen else
                     "Run a graphviz-mindmaps tool inside a selected pyenv virtualenv."),
        epilog=(
            "examples:\n"
            "  %(prog)s gvmm -f notes.otl\n"
            "  %(prog)s create-mm -m\n"
            "  %(prog)s copy-mm justfile archive/\n"
            "  %(prog)s copy-mm montage.yml archive/\n"
            "  %(prog)s move-mm notes.otl archive/\n"
            "  %(prog)s target-make notes.otl\n"
            "  %(prog)s montage -o output.jpg montage.yml\n"
            "  %(prog)s montage-title -s s -t title image.jpg\n"
            "  %(prog)s cache-stats\n"
            "  %(prog)s cache-prune --dry-run\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--pyenv-env",
        default=None if frozen else os.environ.get("PYENV_EXE_ENV", DEFAULT_PYENV_ENV),
        help=(
            "add a pyenv environment to PATH for external tools" if frozen else
            f"pyenv environment name (default: $PYENV_EXE_ENV or {DEFAULT_PYENV_ENV})"
        ),
    )
    parser.add_argument(
        "--pyenv-root",
        default=None if frozen else os.environ.get("PYENV_ROOT", DEFAULT_PYENV_ROOT),
        help=f"pyenv root directory (default: {DEFAULT_PYENV_ROOT})",
    )
    parser.add_argument(
        "command",
        metavar="COMMAND",
        help="supported command: " + ", ".join(SUPPORTED_COMMANDS),
    )
    parser.add_argument(
        "args",
        nargs=argparse.REMAINDER,
        metavar="ARGS",
        help="arguments passed to the command",
    )
    return parser


def build_env(pyenv_root: str, pyenv_env: str) -> dict:
    venv_root = os.path.join(pyenv_root, "versions", pyenv_env)
    venv_bin = os.path.join(venv_root, "bin")

    if not os.path.isdir(venv_bin):
        raise FileNotFoundError(f"pyenv environment not found: {venv_bin}")

    env = os.environ.copy()
    env["PYENV_ROOT"] = pyenv_root
    env["PYENV_VERSION"] = pyenv_env
    env["VIRTUAL_ENV"] = venv_root
    env["PATH"] = venv_bin + os.pathsep + env.get("PATH", "")
    env.pop("PYTHONHOME", None)
    return env


def run_bundled(command, args, parsed):
    from graphviz_mindmaps.cli import main as gvmm
    from graphviz_mindmaps.commands import copy_mm, create_mm, create_montage, move_mm, target_make
    from graphviz_mindmaps.tools import montage, montage_title

    commands = {
        "gvmm": gvmm, "create-mm": create_mm.main, "create-montage": create_montage.main,
        "copy-mm": copy_mm.main, "move-mm": move_mm.main, "target-make": target_make.main,
        "montage": montage.main, "montage-title": montage_title.main,
    }
    if parsed.pyenv_root is not None or parsed.pyenv_env is not None:
        env = build_env(
            parsed.pyenv_root or os.environ.get("PYENV_ROOT", DEFAULT_PYENV_ROOT),
            parsed.pyenv_env or os.environ.get("PYENV_EXE_ENV", DEFAULT_PYENV_ENV),
        )
        os.environ.update(env)
        os.environ.pop("PYTHONHOME", None)

    # Keep the bundle on PATH for generated justfiles that call this launcher.
    os.environ["PATH"] = os.pathsep.join(
        (os.path.join(sys._MEIPASS, "bin"), os.path.dirname(sys.executable), os.environ.get("PATH", ""))
    )
    # Native tools should load the system libraries they were built against.
    if "LD_LIBRARY_PATH_ORIG" in os.environ:
        os.environ["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)

    sys.argv[1:] = args
    return commands[command]()


def main() -> int:
    parser = build_parser()
    parsed = parser.parse_args()
    command = parsed.command

    if command not in SUPPORTED_COMMANDS:
        parser.error("unsupported command %r; expected one of: %s" % (
            parsed.command,
            ", ".join(SUPPORTED_COMMANDS),
        ))

    if command in {"cache-prune", "cache-stats"}:
        argv = ["montage", command] + parsed.args
    else:
        argv = ["create-mm" if command == "create-mindmap" else command] + parsed.args

    if getattr(sys, "frozen", False):
        try:
            return run_bundled(argv[0], argv[1:], parsed)
        except KeyboardInterrupt:
            return 130
        except FileNotFoundError as exc:
            parser.error(str(exc))

    try:
        env = build_env(parsed.pyenv_root, parsed.pyenv_env)
    except FileNotFoundError as exc:
        parser.error(str(exc))

    try:
        result = subprocess.run(argv, env=env)
    except KeyboardInterrupt:
        return 130
    except FileNotFoundError:
        parser.error(
            "command not found in PATH for selected environment: %s" % command
        )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
