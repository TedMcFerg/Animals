# Running an Animals world on a Uypocode processor

**Interface 0.1.0 · Uypocode 6.0 · Manifest 1**

A processor can run [Farm Haven](World_Manifest.json) by loading its program into a workspace and calling `Initialize()`. The world owns its rules and state. The processor owns execution, storage and any language model. Start with ordinary commands. Add semantic processing when the world can already reject an illegal move.

## Open a workspace

1. For a new game, read the UTF-8 manifest. Check the manifest and language versions and every required capability. Report unsupported requirements before creating a playable save. Optional capabilities may be absent.
2. Resolve `dependencies` and `entry` relative to the manifest directory. Require distinct, existing `.uypo` files within that directory. Load dependencies in array order, then the entry once, all in one fresh workspace. Discard an incomplete load.
3. Call `entry_function` with no arguments. The bundled manifest names `Initialize`. It reads the current view and can be called again without resetting play.
4. To resume, reopen the saved workspace and call `Initialize()`. Preserve definitions, bindings, instance identity, field values, accepted extensions and pending requests. A perception record is only a view. For example, it may omit tool durability. Never replay the starting bindings over a save. Older saves can lack the semantic dictionary.

The [manifest](World_Manifest.json) lists the required capabilities. For these programs, support strict dictionaries, structures with inheritance and defaults, instance creation, receiver relations with `Self`, functions, named and positional arguments, local bindings and field writes. Preserve shared references to instances. Records and lists compare by value and operations such as `Set` and `Append` return new values. Support text, numbers, booleans, `Null`, expressions, branching, iteration, `Return`, `Must` and stalls. Resolve world functions referenced by dictionaries when invoked. A declaration marked `Read` must leave game state unchanged.

## Run a turn

Use the [world interface](dictionaries/World_Interface.uypo) directly. These are processor-console expressions for a new Farm Haven game. Run one line at a time.

```text
Initialize()
Evaluate(CommandAction("go barn"))
Apply(CommandAction("go barn"))
World.Perceive("player")
```

The preview allows the move and leaves the player in the yard. The last view places the player in the barn.

| Call | Result |
| --- | --- |
| `Initialize()` or `World.Perceive("player")` | Record with `World`, `Goal`, `Scene`, `Status`, `Actions` and world-specific `State`. Farms also expose `Construction`. |
| `Inspect(Bess)` | Inspection record for an accessible instance. Expose only permitted observations to a player or model. |
| `CommandAction(text)` | Plan with `Actor`, `Choice = "play"` and normalized `Command`. Pass player input as a string value. |
| `Evaluate(plan)` | Decision with `Actor`, `Intent`, `Target`, `Location`, `Inputs`, `Instruments`, `Requirements`, `Duration`, `Consequences` and boolean `Allowed`. |
| `Apply(plan)` | Checks the original plan again against live state and returns result text on success. Read a fresh view afterwards. |
| `Tick(1)` | Attempts one sleep action. Other durations and worlds without sleep fail. |

Use `Actions` for available moves. The bundled worlds also allow `look` and `help`. Stop automatic play at `won` or `lost`. A failed requirement may return `Allowed = False`. An invalid plan, unknown actor or failing `Must` can raise a processor stall instead. Return the failure detail to the caller and leave the turn unapplied.

## Interpret a request

The optional model path uses [Semantic_Interface.uypo](dictionaries/Semantic_Interface.uypo). Its functions return records and perform no writes. The host can use any model or supply recorded proposals for tests.

1. Create `SemanticRequest(RequestId, Actor, Utterance)` with a unique ID in the save. Keep this record under host control. It starts with an empty `Replies` list. Give the model the request, permitted observations and relevant action definitions.
2. Construct `SemanticProposal(Request, Interpretation, Plan, Confidence)` from the response. `Interpretation` is a short player-facing summary. `Plan` is a record and can be empty while clarifying. Require finite numeric confidence and host threshold in [0, 1]. Validate field types before binding data. The model cannot set the actor, threshold, validation result or permission to act.
3. Call `ReviewSemantic(Draft, Threshold)` **before** evaluating any proposed code. The launcher uses 0.80 by default. A score equal to the threshold passes the confidence check.
4. On `NeedsValidation`, independently check the proposed meaning and source as described below. Call `PreviewSemantic(Draft, Threshold, CheckedPlan)` with the resulting plan. It repeats the confidence check, compares the entire plan and actor, then calls `Evaluate`. Only a `Ready` result can proceed to a commit.

Optional named proposal fields have these defaults.

| Field | Meaning |
| --- | --- |
| `Assumptions = []` | Unconfirmed statements, one text value per assumption. Remove each only when resolved. |
| `Objects = []` and `Relations = []` | Lists of proposed Uypocode declarations as inert text. |
| `Invocation = ""` | A proposed read-only expression returning the plan, such as `Player.BuildFence("pasture", "barn")`. Ordinary commands need no source. |
| `Question = ""` | A focused clarification for the player. |

Both review and preview return `RequestId`, `Draft`, `Threshold`, `Status`, `Question` and `Decision`. The decision is `Null` until the world has evaluated a plan.

| Status | Host response |
| --- | --- |
| `Productive_Stall` | A question, unresolved assumption, missing interpretation or low score requires clarification. Save the review and ask its question. |
| `NeedsValidation` | Check intent and candidate source in isolation. No world decision yet. |
| `Blocked` | Report the failed world requirements. Leave resources and active definitions untouched. |
| `Ready` | The preview passed. Recheck before applying the action. |

Persist one pending review per request ID. Match an answer to the current pending question in the same save and actor context. `ClarifySemantic(Review, Answer)` returns the original request with a new `(Question, Answer)` pair appended. Generate and score a fresh draft with that history and current observations. Supersede the old review, reject stale replies and allow cancellation without applying the draft. The host records the stall once, even if its runtime also provides native productive stalls.

Try a clarification in a disposable Farm Haven console. The host supplies the two scores here. The final call previews the move without taking it.

```text
Ask := SemanticRequest("move-1", "player", "Go inside.")
Guess := SemanticProposal(Ask, "Go to the barn", (), 0.79, Question = "Which building?")
Held := ReviewSemantic(Guess, 0.80)
Clarified := ClarifySemantic(Held, "The barn.")
Proposal := SemanticProposal(Clarified, "Go to the barn", CommandAction("go barn"), 0.80)
ReviewSemantic(Proposal, 0.80).Status
PreviewSemantic(Proposal, 0.80, CommandAction("go barn")).Status
```

## Validate and commit a generated relation

For “I want to build a fence around the pasture using wood from the barn,” the model can propose a new [Farmer.BuildFence](tests/generated_fence.uypo) relation and an invocation. The expected plan preserves all three relationships.

```text
(Actor = "player", Choice = "build", Object = "fence", Placement = "around", Site = "pasture", Material = "wood", Source = "barn")
```

- Compare the draft with the player's request and replies. Reject a substituted site or source. For ordinary commands, reconstruct the plan with `CommandAction`.
- Parse the entire generated candidate outside the active workspace. For this example allow only a new read-only plan relation and its invocation. Reject extra statements, writes, redefinitions, unknown dependencies and unsupported object declarations. Check called code for effects too. If isolation or validation is unavailable, decline the extension. Never run raw model output in the live save.
- Evaluate the permitted invocation in isolation. Use its actual return value as `CheckedPlan`. For a fence, the world supplies `Cost`, `EnoughWood`, `SiteFits` and `Able`. At the start of Farm Haven, four wood are available and eight are needed. A confident interpretation still returns `Blocked`.
- For a ready request, start a transaction or create a private workspace copy. Check the request is current and uncommitted. Revalidate the same candidate and plan against live state. Stage approved definitions, call `Apply(CheckedPlan)` once, and commit the registry, world changes, completion record and closure of any pending question together. Return the saved result on a retry of a committed request ID.
- On failure, roll back all staged changes. Report the failing stage and detail. Recheck a stale preview against the new state. Keep any unresolved question available for retry. A parser error or model outage should be reported as such. Never lower the threshold to recover.

A successful build consumes eight wood and records the enclosure in that save. Reuse the accepted relation on a later request. The occupied site and depleted stock prevent a second build.

## Connect the terminal player

With the reference processor, run from the repository root and use a fresh save filename.

```sh
python play.py World_Manifest.json --processor /path/to/processor.py --save haven.db
python play.py --resume haven.db --processor /path/to/processor.py
```

To replace the processor, supply an importable module with `python play.py World_Manifest.json --adapter my_adapter`. Implement `open_world(world, save, *, model, threshold)` as a context manager. The paths are Python `Path` values. A missing world means resume, and a missing save means a temporary session. A bare world script uses the bundled manifest dependencies with that script as the entry.

The session exposes `view()` returning a view, `preview(text)` returning a decision and `play(text)` returning result text. Raise `ValueError` for recoverable player errors. Optionally provide `build(ask)` for construction, where `ask(prompt)` returns player text. Omit it or set it to `None` when unavailable.

The [Python adapter](uypocessor_adapter.py) runs commands offline by default. With `--model`, its [construction demo](examples/build.py) uses the processor's own proposal and clarification flow. It queues registration and execution separately. The portable review functions and atomic commit requirements above describe the integration for a replacement processor. The demo does not provide an atomic transaction or a general natural-language game loop.

## Test without a model

Load [tests/semantic.uypo](tests/semantic.uypo) after a fresh Farm Haven world. Run these lines in a disposable processor console.

```text
CheckSemantic()
PreviewFenceRequest().Status
Apply(CommandAction("go barn"))
Apply(CommandAction("go forest"))
Apply(CommandAction("gather wood"))
PreviewFenceRequest().Status
Hammer.Wear(100)
PreviewFenceRequest().Status
```

Expect `PASS` followed by fence statuses `Blocked`, `Ready` and `Blocked`. The test uses a literal checked plan and deliberately damages the hammer. No fence should appear. `CheckSemantic()` also runs on the two smaller worlds. For generation, restart and failure tests, follow the [processor challenge set](Processor_Challenge_Set.md) and record live and replay results separately.
