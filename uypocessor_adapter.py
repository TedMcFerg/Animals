"""Adapter for the external Python Uypocessor. No processor code is bundled."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

MANIFEST = Path(__file__).resolve().with_name("World_Manifest.json")
CAPABILITIES = {"stateful_workspace", "instance_references", "relations", "records", "lists",
                "persistent_workspace", "semantic_generation", "productive_stalls"}


def _program(world):
    """Resolve paths relative to the manifest, regardless of the working directory.

    A standalone .uypo script selects a different entry with the bundled
    dictionaries. An explicit manifest supplies its own complete load order.
    """
    explicit = world.suffix == ".json"
    manifest = world if explicit else MANIFEST
    root = manifest.resolve().parent
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or spec.get("manifest_version") != 1:
        raise ValueError("Expected world manifest version 1.")
    if (spec.get("language"), spec.get("language_version")) != ("Uypocode", "6.0"):
        raise ValueError("This adapter requires Uypocode 6.0.")
    if spec.get("entry_function") != "Initialize":
        raise ValueError("The world must export Initialize().")
    capabilities = spec.get("capabilities")
    required = capabilities.get("required") if isinstance(capabilities, dict) else None
    if not isinstance(required, list) or not all(isinstance(x, str) for x in required):
        raise ValueError("Expected a list of required capabilities.")
    missing = set(required) - CAPABILITIES
    if missing:
        raise ValueError("Unsupported capabilities: " + ", ".join(sorted(missing)))

    def resolve(name):
        if not isinstance(name, str) or Path(name).is_absolute():
            raise ValueError("Expected a relative Uypocode path.")
        path = (root / name).resolve()
        if not path.is_relative_to(root) or path.suffix != ".uypo" or not path.is_file():
            raise ValueError(f"Invalid or missing Uypocode file in manifest: {name}")
        return path

    dependencies = spec.get("dependencies")
    if not isinstance(dependencies, list):
        raise ValueError("Expected an ordered list of dependencies.")
    files = [resolve(name) for name in dependencies]
    files.append(resolve(spec.get("entry")) if explicit else world.resolve())
    if len(set(files)) != len(files):
        raise ValueError("Each program file must be loaded only once.")
    return files


def _result(row):
    if not row:
        raise RuntimeError("The processor returned no result.")
    if row["status"] != "Done":
        reason = row.get("result") or {}
        raise ValueError(reason.get("detail") or row["status"])
    return row["result"]


class Session:
    def __init__(self, engine, model):
        self.engine = engine
        self.build = self._build if model else None

    def _load(self, path):
        ids = self.engine.load_path(str(path))
        if not ids:
            raise ValueError(f"Could not load {path.name}.")
        for _ in ids:
            _result(self.engine.step_once())

    def _call(self, source):
        # Use canonical mode even when a language model is available.
        ids = self.engine.ingest(source, from_file=True)
        if len(ids) != 1:
            raise ValueError("Expected one world expression.")
        return _result(self.engine.step_once())

    def view(self):
        return self._call('World.Perceive("player")')

    def preview(self, text):
        return self._call(f"Evaluate(CommandAction({json.dumps(text)}))")

    def play(self, text):
        # A command is always a single string literal, never executable source.
        if not self.preview(text)["Allowed"]:
            raise ValueError("That move is unavailable. Choose a listed move, look or help.")
        return self._call(f"Apply(CommandAction({json.dumps(text)}))")

    def _build(self, ask):
        from examples.build import run
        return run(self.engine, ask)


def _check_save(path):
    if not path.is_file():
        raise ValueError(f"Save file missing: {path}")
    # Validate before opening with the processor, which initializes its schema.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM registry_modules WHERE module_name='World_Interface'").fetchone():
            raise ValueError("Save lacks World_Interface. Resume it with its original processor.")
        if db.execute("SELECT 1 FROM instruction_queue WHERE status IN ('Pending','Running')").fetchone():
            raise ValueError("Finish pending instructions with the original processor before resuming.")


@contextmanager
def open_world(world, save, *, model=None, threshold=0.8):
    """Load trusted world files once. The SQLite workspace is the save."""
    try:
        from processor import UypoProcessor
    except ModuleNotFoundError as exc:
        if exc.name != "processor":
            raise
        raise ImportError("Use --processor /path/to/processor.py or set PYTHONPATH.") from exc

    with TemporaryDirectory() as tmp:
        path = save if save is not None else Path(tmp) / "session.db"
        creating = world is not None
        try:
            if creating:
                files = _program(world)
                try:
                    path.touch(exist_ok=False)
                except FileExistsError:
                    raise ValueError(f"Save already exists. Use --resume {path} or a new filename.") from None
            else:
                _check_save(path)
            ready = False
            try:
                engine = UypoProcessor(str(path), ollama_model=model, confidence_threshold=threshold,
                                       confirm_proposals=True, passive_sweep=False)
                with closing(engine.db.conn):
                    session = Session(engine, model)
                    if creating:
                        for source in files:
                            session._load(source)
                    view = session._call("Initialize()")
                    fields = {"World", "Goal", "Scene", "Actions", "Status", "State"}
                    if not isinstance(view, dict) or not fields.issubset(view):
                        raise ValueError("The world did not return a complete initial view.")
                    ready = True
                    yield session
            finally:
                if creating and not ready:
                    path.unlink(missing_ok=True)
        except sqlite3.Error as exc:
            raise RuntimeError(f"Cannot use workspace {path}: {exc}") from exc
