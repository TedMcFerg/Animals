# Animals

In **Farm Haven**, the last ferry leaves on day three. Get one jug of milk and two eggs to Nell at the landing before it goes. Pip needs feed, Bess needs water as well as feed, and an unfed cow can wander into the forest.

Animals is a text game and a proof of concept for replaceable Uypocode processors. The farm, its inhabitants and the rules for changing them live in Uypocode. The Python terminal player sends commands to a processor through an adapter. Ordinary play works offline. An optional language model can propose a new construction relation.

## Play Farm Haven

Use Python 3.12 for the tested setup. From the repository root, you can list the worlds with just Python.

```sh
python play.py --list
```

To play with the default adapter, supply a separate copy of the **Python Uypocessor for Uypocode 6.0**. Its directory should contain `processor.py`, `uypo_parser.py` and `workspace_db.py`. The [requirements file](requirements.txt) installs Lark and Rich for that processor. The processor itself is distributed separately.

On macOS or Linux, replace the example path below with the directory containing those three files. Use a new filename for your first save.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export PYTHONPATH="/path/to/processor-directory"
python play.py World_Manifest.json --save haven.db
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` and set `$env:PYTHONPATH = "C:\path\to\processor-directory"`. For a single launch on either platform, you can pass `--processor /path/to/processor.py` instead of setting `PYTHONPATH`.

### Your first morning

Enter one command per line at the game prompt.

```text
/preview go barn
go barn
take feed
feed pip
/state
```

The preview checks the move without taking it. After feeding Pip, take another ration for Bess. You can draw water at the pond on your way to the pasture. Type `help` for the farm routine and `/help` for terminal commands.

Type `/quit` to close the game. Reopen the same save in the configured environment with the following command.

```sh
python play.py --resume haven.db
```

Omit `--save` for a temporary game. Each save holds its own world state and definitions. A new game loads the current files, while a resumed game uses its saved definitions.

## Try a generated fence

Start a fresh session with a running local Ollama server and replace `YOUR_LOCAL_MODEL` with an installed model name.

```sh
python play.py Farm_Haven --model YOUR_LOCAL_MODEL --threshold 0.8
```

The barn starts with four wood. A fence costs eight. Try the following moves to stock the barn, then type `/build` on its own line.

```text
go barn
go forest
gather wood
/build
```

When prompted, enter the request.

> I want to build a fence around the pasture using wood from the barn.

The processor asks the model for a reusable relation. If confidence falls below the threshold, a productive stall holds the request for clarification. The world checks wood, the pasture perimeter and the builder's ability. A successful build uses eight wood and keeps Bess in the pasture even if she goes unfed overnight.

The terminal's free-form input currently covers construction through `/build`. Other turns use the listed moves. See the [construction example](examples/README.md) for the smaller farm, which starts with ten wood, and a way to test without a live model.

## Run another world or processor

| World | What to try |
| --- | --- |
| [Farm_Haven](worlds/Farm_Haven.uypo) | `python play.py Farm_Haven` starts the delivery game defined by [World_Manifest.json](World_Manifest.json). |
| [farm](worlds/farm.uypo) | `python play.py farm` starts a smaller feeding and construction scenario. |
| [bell](worlds/bell.uypo) | `python play.py bell` accepts `ring`. Use it to check a new processor with one action. |

For a replacement processor, start with the [processor interface](Processor_Interface.md). A processor can read the manifest directly, load the [dictionaries](dictionaries/) in order, load the entry world once and call `Initialize()`. To reuse the terminal, provide an importable adapter and run `python play.py World_Manifest.json --adapter my_adapter`.

The [world interface](dictionaries/World_Interface.uypo) separates preview from execution. The [semantic interface](dictionaries/Semantic_Interface.uypo) represents requests, drafts, clarifications and decisions. The reference construction demo uses its own review flow and queues registration and execution separately.

## Run the checks

With the reference processor directory on `PYTHONPATH`, run the following from the repository root.

```sh
python -m unittest discover -s tests -v
python examples/check_build.py
```

These checks run offline with scripted model responses where needed. If the processor is unavailable, run only the first command. It skips the integration tests. Use the [processor challenge set](Processor_Challenge_Set.md) to compare live generation, clarification and saved results across processors.

## Project history

Animals began as a Python practice project about managing a farm across seasons and trading animals and supplies. The original Python files remain in the repository. Seasonal play and trading are longer-term goals. Use [play.py](play.py) for the current game.
