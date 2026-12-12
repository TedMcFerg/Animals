# One file per world

Each .uypo file is a complete program. Load one into a fresh workspace, then call
`Play("help")` or `Play("look")`. Each turn takes one text command and returns
text or a Uypocode stall. The world defines its own verbs, state and rules.

## Start a game

Use a separate installation of a compatible Uypocode v6 processor. These
examples use the Python Uypocessor CLI with Lark and Rich installed. From the
Animals repository root, substitute the path to your processor.

```sh
python /path/to/processor.py --db farm.db --load worlds/farm.uypo --no-ollama --no-sweep
```

The ferry arrives on day three. You have three rations and two nights to fill
an order for one jug of milk and two eggs. Each animal can eat once per day.
Try these calls at the processor prompt.

```uypocode
Play("help")
Play("look")
Play("feed pip")
Play("feed bess")
Play("sleep")
Play("look")
```

Type `:quit` to exit. **Resume without --load** so the initial bindings
do not replace your current farm. Use a new database filename for a new game.

```sh
python /path/to/processor.py --db farm.db --no-ollama --no-sweep
```

## Swap worlds

```sh
python /path/to/processor.py --db bell.db --load worlds/bell.uypo --no-ollama --no-sweep
```

Try `Play("ring")` twice, then `Play("look")`. The tower should show two rings.
The farm save stays separate. Load individual files because both declare Play
and Look.

## Swap processors

Use the other processor's own load command and give it the same source file.
It needs to evaluate v6 structures, instance references, relations, functions,
guards, conditionals, text methods and top-level bindings across calls.
Only the Python Uypocessor has been tested. Its database and CLI flags are
specific to that implementation. The worlds require no model calls. A language
model can translate player requests into the same Play calls.

## Quick compatibility check

With a fresh farm, feed Pip twice on day one. The second call should stall and
leave two rations. Feed Bess and sleep. Expect day 2, one ration, one milk and
one egg. Feed Pip and sleep to complete the order. With a new farm, sleep twice
without feeding to see the missed ferry order.
