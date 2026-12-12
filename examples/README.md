# Generating a construction relation

> I want to build a fence around the pasture using wood from the barn.

The farm starts without a BuildFence relation. It knows how much material
a design requires, what the player can do, and what already occupies the
pasture. A processor can expose these facts to a model through
`Perceive().Construction`. Send free-form requests to the processor.
`Play("...")` handles the small built-in command list.

## Contract for a new processor

1. Ask the model to generate a read-only relation on Farmer and a call
   with the selected site and source. Keep its confidence separate from
   world facts. The world has no model or confidence setting.
2. Below the configured threshold, preserve the request, draft and question
   in a Productive_Stall. Ask for the uncertain detail, for example
   "Where should the wood come from?" Pass the answer together with the
   original request for reassessment. Leave the game and relation registry
   alone while waiting.
3. At or above the threshold, validate the proposal before registration.
   Allow a plan record and one guarded call. Reject unrelated statements,
   writes, replacements of existing definitions and invented rules. Compare
   the proposal with the player's requested actor, action and resources.
4. Preview the plan with `CheckBuild(plan)`. A known shortage, occupied site
   or unqualified player blocks the build. These are gameplay failures.
   Clarification only helps when the intended action is uncertain.
5. Once allowed, register the relation in this save and execute
   `Build(plan)`. The world checks live facts again and writes the full
   yard once. Resolve a pending question only after success. A processor
   with transactions can commit registration and the world update together.

The model's relation turns three links into data.

| Requested link | Plan fields |
| --- | --- |
| Player.choose.build.fence | Actor, Choice, Object |
| fence.around.pasture | Object, Placement, Site |
| barn.wood.fence | Source, Material, Object |

The proof of concept has one design. Four sections at two wood per section
cost eight. The barn starts with ten. Carpentry level one, permission to
build and a clear, unoccupied perimeter are required. A successful build
leaves two wood and records who built the fence, where, when, and with what.

## Test the world on any compatible processor

Load `worlds/farm.uypo` in a fresh workspace. Then load
`tests/generated_fence.uypo` as a sample model response. It only declares
a relation. Inspect the result before committing the build.

```uypocode
Plan := Player.BuildFence("pasture", "barn")
CheckBuild(Plan)
Build(Plan)
Perceive().Construction
```

The preview should report Cost 8 and three true checks. Repeat the build
to see a blocked action. To run the regression suite, load the world,
sample relation and `tests/build.uypo` in that order in a separate fresh
workspace, then call `CheckFence()`. This test changes its own farm.

## Optional Python processor demo

This folder is an example client for the current Python Uypocessor. The
world runs independently. From the repository root, point PYTHONPATH to
the directory containing processor.py, uypo_parser.py and workspace_db.py.
Install the processor's dependencies, including Lark and Rich.

```sh
export PYTHONPATH=/path/to/processor-directory
python examples/check_build.py
python examples/build.py --db construction.db --model YOUR_LOCAL_MODEL --threshold 0.8
```

The first command after export uses scripted Ollama responses. The second
needs a running local Ollama server and an installed model. Use a fresh
database for each run. Enter the request above when prompted. This client
handles one request with follow-up questions. It restricts accepted output
to one specific relation shape, checks the proposal and prints the result.
The model may need a retry if it returns different syntax. For this test,
use one writer and a fresh farm. The Python processor registers the relation
and runs the build as separate steps. A crash between steps can leave a
registered relation without a fence.

Resume with the same processor and database, without loading the farm again.

```sh
python /path/to/processor-directory/processor.py --db construction.db --no-ollama --no-sweep
```

Use `Perceive().Construction` to inspect the saved result. Keep local
database files outside version control.
