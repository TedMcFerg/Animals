"""Play a Uypocode world from the terminal.

    python play.py --list
    python play.py World_Manifest.json --processor /path/to/processor.py
    python play.py farm --processor /path/to/processor.py --save farm.db
    python play.py --resume farm.db --processor /path/to/processor.py
    python play.py farm --model YOUR_LOCAL_MODEL
    python play.py bell

If processor.py is on PYTHONPATH, omit --processor. Use --adapter MODULE
to replace the default Python Uypocessor integration. The module supplies
open_world(world, save, *, model, threshold) as a context manager. Its
session provides view(), preview(text), play(text) and optionally build(ask).
A missing world means resume. A missing save means a temporary session.
"""
import argparse
import importlib
import json
from pathlib import Path
import sys

WORLDS = Path(__file__).resolve().parent / "worlds"


def world_path(name):
    path = Path(name)
    if not path.suffix and path.name == name:
        path = WORLDS / (name + ".uypo")
    if path.suffix not in (".uypo", ".json") or not path.is_file():
        raise ValueError(f"Unknown world {name!r}. Use --list or a trusted .uypo or .json file.")
    return path.resolve()


def interact(session, ask=input, show=print):
    view = session.view()
    show(view["World"])
    show(view["Goal"])
    show(view["Scene"])
    shortcuts = ["<move>", "/preview MOVE", "/state", "/help", "/quit"]
    can_build = bool(getattr(session, "build", None)) and "Construction" in view
    if can_build:
        shortcuts.insert(2, "/build")
    show("   ".join(shortcuts))
    while True:
        actions = view["Actions"]
        if actions:
            show("Moves  " + " | ".join(actions))
        else:
            show("Status  " + view["Status"])
        line = ask("> ").strip()
        if not line:
            continue
        verb, _, rest = line.partition(" ")
        verb = verb.lower()
        if verb in ("/quit", "quit", "exit"):
            return
        try:
            if verb == "/state":
                show(json.dumps(view, indent=2, ensure_ascii=False))
            elif verb == "/help":
                show("Type a listed move or look. /preview MOVE checks it without playing.")
                show("/state shows the full view. /quit closes this session.")
                if can_build:
                    show("/build asks the configured local model for a construction plan.")
            elif verb == "/preview":
                if not rest.strip():
                    raise ValueError("Use /preview followed by a move.")
                show(json.dumps(session.preview(rest.strip()), indent=2, ensure_ascii=False))
            elif verb == "/build":
                if not can_build:
                    raise ValueError("Construction requires a supporting world and --model.")
                if rest.strip():
                    raise ValueError("Enter /build alone, then describe your request.")
                show(session.build(ask))
            elif verb.startswith("/"):
                show("Unknown shortcut. Enter /help.")
            else:
                show(session.play(line))
        except ValueError as exc:
            show(str(exc))
        view = session.view()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("world", nargs="?", help="Bundled name, .uypo file or trusted .json manifest")
    parser.add_argument("--list", action="store_true", help="List bundled worlds and exit")
    saves = parser.add_mutually_exclusive_group()
    saves.add_argument("--save", type=Path, help="Create a new save and persist every turn")
    saves.add_argument("--resume", type=Path, help="Reopen a save without loading the world again")
    parser.add_argument("--processor", type=Path, help="Processor module directory or processor.py")
    parser.add_argument("--adapter", default="uypocessor_adapter", help="Python integration module")
    parser.add_argument("--model", help="Local Ollama model for /build. Offline by default.")
    parser.add_argument("--threshold", type=float, default=0.8, help="Construction confidence threshold")
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(sorted(p.stem for p in WORLDS.glob("*.uypo"))))
        return 0
    if (args.world is None) == (args.resume is None):
        parser.error("Choose a world for a new game or use --resume SAVE.")
    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1.")
    if args.processor:
        path = args.processor.resolve()
        if path.name == "processor.py" and path.is_file():
            path = path.parent
        if not path.is_dir():
            parser.error("--processor must point to a module directory or processor.py.")
        if args.adapter == "uypocessor_adapter" and not (path / "processor.py").is_file():
            parser.error("The processor directory must contain processor.py.")
        sys.path.insert(0, str(path))
    try:
        world = world_path(args.world) if args.world else None
        adapter = importlib.import_module(args.adapter)
        if not callable(getattr(adapter, "open_world", None)):
            raise ValueError(f"{args.adapter} does not provide open_world().")
        save = args.resume or args.save
        with adapter.open_world(world, save, model=args.model, threshold=args.threshold) as session:
            print(f"Saving to {save}" if save else "Temporary game. Use --save FILE to keep a new game.")
            interact(session)
    except (EOFError, KeyboardInterrupt):
        print()
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(f"Cannot run world. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
