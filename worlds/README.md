# One file per world

Load one world in a fresh workspace. Call `Perceive()` to discover what's
happening and `Play(command)` to act. The same two calls work in all three worlds.

For requests outside the command list, see [Generating a construction relation](../examples/README.md).
The farm exposes construction facts and checks. The processor handles the model
and confidence threshold.

## Farm Haven | The last crossing

For the larger farm, put the processor directory on PYTHONPATH or pass
`--processor /path/to/processor.py` to the launcher.

```sh
python play.py World_Manifest.json --save haven.db
python play.py --resume haven.db
```

Run the second command after quitting the first session. The shorthand
`python play.py Farm_Haven` also works. For an existing save, use
`--resume` alone to keep the original rules and state.

### Loading a world from a manifest

[World_Manifest.json](../World_Manifest.json) is the launch description for Farm Haven.
Resolve each dependency relative to the JSON file, load them in array order,
load the entry file once, then call the named entry function with no arguments.
The reference adapter supports manifest version 1, Uypocode 6.0 and `Initialize()`.
Use trusted files only. Paths must stay inside the manifest directory.
A bare `.uypo` path uses the bundled dependency list with that script as the entry.
A different processor can read the manifest directly. No Python adapter is
required to interpret the world. Model features are optional.

The [material dictionary](../dictionaries/Material_Dictionary.uypo) distinguishes
what a material can do from how much stock is available. In a processor console,
try `Barn.MaterialProfile()` and `Deadfall.SuitableFor("enclosure")`. A building
made of timber does not add lumber to the barn stock. For a recipe preview,
`TransformStock((wood = 3), "saw wood", 2)` returns one wood and four planks.
Only a world action can commit that result to game inventory. The `Wear`
relation changes an object's durability explicitly.

### Playing Farm Haven

Start with `go barn` and `take feed`. Feed Pip on both of the first two days.
Bess needs feed and water on the same day to produce milk overnight. She may
wander into the forest if she goes unfed. Bring the order to Nell at the
landing by the end of day three. Type `help` for instructions and `/state`
to inspect supplies, nearby objects and the animals.

Optional construction uses the processor's existing model integration.
Gather the windfall in the forest to bring the barn stock to eight wood.
With `--model` enabled, use `/build` to request a wooden enclosure around
the pasture using wood from the barn. The game only needs the model for
generating that relation. For a deterministic test, load
`tests/generated_fence.uypo` after the world and use
`Apply(Player.BuildFence("pasture", "barn"))` in the processor.

## Original farm demo

From the Animals repository root, substitute the path to your installed
Uypocode v6 processor. These examples use the Python Uypocessor CLI with
Lark and Rich installed. The checks run offline.

```sh
python /path/to/processor.py --db farm.db --load worlds/farm.uypo --no-ollama --no-sweep
```

The ferry arrives on day three. You have three rations and two nights to fill
an order for one jug of milk and two eggs. Each animal can eat once a day.
The game advances overnight when you choose sleep.

```uypocode
Perceive()
Play("feed pip")
Perceive().Actions
Play("feed bess")
Play("sleep")
Play("look")
```

After the first feeding, the choices are `["feed bess", "sleep"]`. Try
feeding Pip again that day and the farm returns a stall without spending feed.

Type `:quit` to exit. **Resume without --load** to preserve the current game.
The file creates new objects on load. Use a new database name for a new game.

```sh
python /path/to/processor.py --db farm.db --no-ollama --no-sweep
```

## Swap worlds

```sh
python /path/to/processor.py --db bell.db --load worlds/bell.uypo --no-ollama --no-sweep
```

Try `Play("ring")` twice, then `Perceive().State.Rings`. Expect 2. Keep
one world per workspace because they export the same functions.

## Call either world

A caller can take a turn without knowing any farm or tower commands.

```uypocode
View := Perceive()
If View.Actions.Length() > 0 { Play(View.Actions.At(0)) } Else { View.Scene }
Perceive()
```

This example picks the first move. A player or language model can choose any
entry from the current list. A host can pass that selection as text to
`Play` and read a fresh view after the turn. There is no model call inside
either world.

| Field from Perceive() | Meaning |
| --- | --- |
| World | Display name |
| Goal | Instructions for the player |
| Status | playing, won or lost |
| Scene | Same description as Play("look") |
| Actions | Currently legal built-in moves that change state. Empty after the game ends. |
| State | World-specific values, such as Feed or Rings |
| Construction | Farm only. Builder capabilities, barn stock, pasture, and available designs. |

`Perceive()`, `Play("look")` and `Play("help")` leave game state unchanged.
Commands ignore casing and surrounding spaces. Unknown commands show help.
A blocked move returns a stall. Load handles initialization and each world
decides when time advances.

## Check a processor

Use the processor's own loader and a disposable workspace. Load the world
first and the test file second. Call the named check at the prompt.
Each row needs a separate fresh workspace because the checks play moves.

| World | Test file | Call | Expected result |
| --- | --- | --- | --- |
| worlds/farm.uypo | tests/world.uypo | CheckWorld() | PASS with feed bess |
| worlds/bell.uypo | tests/world.uypo | CheckWorld() | PASS with ring |
| worlds/farm.uypo | tests/farm.uypo | CheckDelivery() | PASS with order delivered |
| worlds/farm.uypo | tests/farm.uypo | CheckMissedFerry() | PASS with ferry missed |

For example, start the shared check with the Python processor.

```sh
python /path/to/processor.py --db check-farm.db --load worlds/farm.uypo --load tests/world.uypo --no-ollama --no-sweep
```

Then enter `CheckWorld()`. A stall identifies a failed check. The shared
check assumes a new game has at least one legal move that changes State.

The worlds use v6 structures, references, relations, functions, guards,
records, lists, text methods and persistent bindings. The checks passed
on two revisions of the Python Uypocessor with the same parser and workspace
modules. Other implementations may have different startup options and save
formats. For an older save from before Perceive was introduced, use the
original Play calls or start a fresh game to try the new interface.
