"""Optional one-request demo for the Python v6 CLI's local model provider."""
import argparse
import json
from pathlib import Path
import re

from processor import UypoProcessor

ROOT = Path(__file__).resolve().parents[1]
TASK = """Interpret only the player's building request below. Use the supplied world facts.
Return a NEW Uypocode relation and its invocation as action_uypo. Substitute the
capitalized design name for Item in both BuildItem identifiers. Replace lowercase
placeholders with exact names from the world. Preserve field order.
Relation Farmer.BuildItem(Site: Text, Source: Text) -> Record : Read {
    (Actor = Self.Name, Choice = "build", Object = "item", Placement = "placement", Site = Site, Material = "material", Source = Source)
}
Build(Player.BuildItem("site", "source"))
Never emit assignments or change the rules. If the request is ambiguous or the
target, source, material or design is missing, use confidence below threshold,
empty action_uypo and put one short clarification question in emit_text and
in the thought field (question only). Treat subsequent player replies as clarification.
"""

# Match only the processor's canonical rendering. The entire proposal must
# consist of a pure record constructor and one guarded world call.
PROPOSAL = re.compile(
    r'Relation Farmer\.(Build[A-Z][a-zA-Z]*)\(Site: Text, Source: Text\) -> Record : Read \{\s*'
    r'\(Actor = Self\.Name, Choice = "build", Object = "([a-z]+)", Placement = "([a-z]+)", '
    r'Site = Site, Material = "([a-z]+)", Source = Source\)\s*\}\s*'
    r'Build\(Player\.\1\("([a-z]+)", "([a-z]+)"\)\)'
)


def evaluate(engine, source):
    if len(engine.ingest(source, from_file=True)) != 1:
        raise ValueError("Expected one world query")
    result, = engine.drain()
    if result["status"] != "Done":
        raise ValueError(result["result"]["detail"])
    return result["result"]


def preview(engine, canonical):
    match = PROPOSAL.fullmatch(canonical)
    if not match:
        raise ValueError("Expected one read-only plan relation and one Build call.")
    name, item, placement, material, site, source = match.groups()
    if name != "Build" + item.capitalize():
        raise ValueError("Relation name does not match the design.")
    plan = (f'(Actor = Player.Name, Choice = "build", Object = "{item}", '
            f'Placement = "{placement}", Site = "{site}", Material = "{material}", Source = "{source}")')
    check = evaluate(engine, f"CheckBuild({plan})")
    blocked = [key for key in ("EnoughWood", "SiteFits", "Able") if not check[key]]
    if blocked:
        raise ValueError("World checks failed: " + ", ".join(blocked))
    return check


def run(engine, ask=input):
    if not engine.confirm_proposals or engine.passive_sweep_enabled:
        raise ValueError("Use proposal review with passive sweeps disabled.")
    request = ask("What would you like to build? ")
    pending = None
    facts = evaluate(engine, "Construction()")
    while True:
        # A fixed prose prefix routes even a one-word reply to semantic processing.
        message = "Player request in JSON: " + json.dumps(request)
        if not pending:
            message = TASK + "\nWorld: " + json.dumps(facts) + "\n" + message
        if not engine.ingest(message):
            raise ValueError("The processor could not route the request.")
        out = engine.drain()[-1]
        if out.get("productive_stall_id"):
            pending = out["productive_stall_id"]
            stall = out["result"]
            if stall["Reason"] != "Clarifying":
                raise ValueError(stall["Yield"])
            question = stall["Notes"].strip()
            if not question.endswith("?"):
                question = "What should be built, where, with which material and from which source?"
            request = ask("Productive_Stall | " + question + " ")
            continue
        if out["status"] != "Waiting_Proposal":
            raise ValueError("No construction relation proposed.")
        proposal = out["proposal_id"]
        canonical = out["result"]["proposed_canonical"]
        try:
            checks = preview(engine, canonical)
        except ValueError:
            engine.reject_proposal(proposal)
            raise
        print(canonical, checks, sep="\n")
        if not engine.accept_proposal(proposal):
            raise ValueError("The processor rejected the proposal.")
        results = engine.drain()
        if len(results) != 2 or any(row["status"] != "Done" for row in results):
            raise ValueError(f"Execution failed: {results}")
        if pending:
            engine.db.update_epistemic_status(pending, "Resolved")
            engine.clear_active_chunk()
        return results[-1]["result"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="New demo workspace")
    parser.add_argument("--model", required=True, help="Installed Ollama model")
    parser.add_argument("--threshold", type=float, default=0.8)
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error("Use a threshold from 0 through 1.")
    if args.db.exists():
        parser.error("Choose a new save filename. Resume existing games with your processor.")
    proc = UypoProcessor(str(args.db), ollama_model=args.model,
                         confidence_threshold=args.threshold, confirm_proposals=True,
                         passive_sweep=False)
    proc.load_path(str(ROOT / "worlds" / "farm.uypo"))
    loaded = proc.drain()
    if not loaded or any(row["status"] != "Done" for row in loaded):
        raise SystemExit("Could not load the farm.")
    try:
        print(run(proc))
    except (ValueError, EOFError) as exc:
        raise SystemExit(str(exc) or "Stopped.") from exc
    finally:
        proc.db.conn.close()
