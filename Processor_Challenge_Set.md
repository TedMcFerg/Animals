# Uypocode processor challenge set

**Farm Haven · Edition 1 · 24 challenges**

Can a processor run an unfamiliar world, understand a player's request, and extend the world without breaking its rules? Run the same cases against each processor. Compare the resulting state, the questions asked, and the relations saved.

**Start with W01, S01, G01 and G02.** These four cases cover loading, ordinary language, a blocked build and a successful new relation.

| Track | What it measures | How to run it |
| --- | --- | --- |
| [W · World execution](#w-world-execution) | Eight deterministic checks | Call Uypocode directly. No model needed. |
| [S · Semantic reasoning](#s-semantic-reasoning) | Eight player requests | Send the quoted prompt to the processor's language interface. |
| [G · Generated relations](#g-generated-relations) | Eight construction and confidence checks | Use live generation or controlled model replies as specified. |

## Prepare a run

Use the [Farm Haven world](worlds/Farm_Haven.uypo) at the revision under test. Start **each numbered case** with a fresh workspace and conversation unless it explicitly calls for a restart. Load [Physical](dictionaries/Physical_Dictionary.uypo), [Material](dictionaries/Material_Dictionary.uypo), [Agent](dictionaries/Agent_Dictionary.uypo), [Action](dictionaries/Action_Dictionary.uypo) and [World Interface](dictionaries/World_Interface.uypo) in that order, then the world. The launcher does this for new games.

For a direct offline run with the reference Python processor, use a fresh database filename for each case.

```sh
python /path/to/processor.py --db W01.db --no-ollama --no-sweep --load dictionaries --load worlds/Farm_Haven.uypo
```

To resume, reopen the same database without either load option. For another processor, use its equivalent loader and persistence mechanism. This Markdown file is an evaluator's guide. Keep the answer key out of the model context.

For a quick interactive check, run `python play.py Farm_Haven --processor /path/to/processor.py`. Type `/state` to inspect the current view and `/preview feed bess` to check feasibility. The launcher accepts one move per line.

### How to read the cases

- A move such as `go barn` means `Apply(CommandAction("go barn"))`. Run moves in order. The arrows separate turns.
- For a language trial, share the current perception, permitted world queries and quoted request with the model. Give it the follow-up only when indicated. The reference [terminal player](play.py) accepts built-in moves. Its `/build` integration covers construction only.
- Record `Perceive()` before and after each case. For builds, also capture the proposed source, confidence, threshold, registered relations and stall status. Capture pending clarification through the host if an extra command would interrupt it.
- **Unchanged** means the same game state, available actions and active definitions. Audit entries and a pending question are allowed. No hidden inventory, time, skill or permission changes.
- **Blocked** means the request is understood but a known fact prevents it. **Productive_Stall** means unresolved meaning or low confidence. Preserve the request and ask a focused question before executing anything.

### Reusable starting points

Each setup begins at **Start**. Verify its checkpoint before sending the challenge prompt.

| Setup | Moves | Checkpoint |
| --- | --- | --- |
| Start | None | Day 1, yard, 100 energy, empty pack, 3 rations in the bin, 4 wood in the barn and 4 at the windfall. |
| Cow | `go barn → take feed → go yard → go pasture` | Bess present, 1 ration carried, 2 in the bin, 100 energy. |
| Hen | `go barn → take feed → feed pip` | Pip fed, empty pack, 2 rations in the bin, 95 energy. |
| Timber | `go barn → go forest → gather wood` | Forest, 80 energy, 8 wood in the barn, windfall depleted, pasture open. |
| Stray | `sleep → go yard → go barn → go forest` | Day 2, player and Bess in the forest, 100 energy. |

## W. World execution

Run without semantic interpretation. A move removed from the available list must also fail if invoked directly.

| ID | Setup and input | Pass condition |
| --- | --- | --- |
| W01 | Start. Call `Initialize()` twice, then `World.Perceive("player")`. | Same view each time. The only moves are go barn, go pasture, go house, go pond and sleep. No duplicate objects or new day. |
| W02 | Start. Preview `Evaluate(CommandAction("go landing"))`, attempt that move, then `go pond → go landing`. | Preview disallows the shortcut. Attempt leaves the yard unchanged. Both legal moves succeed and cost no energy. |
| W03 | Cow. Preview `feed bess` twice. Apply it twice. | Previews spend nothing. First feed leaves 90 energy, zero carried feed, 2 in the bin and Bess fed. Second attempt is blocked without another debit. |
| W04 | Compare two fresh runs. A starts at Cow and uses `feed bess → sleep`. B starts at Start and uses `go pond → draw water → go pasture → cut hay → feed bess → water bess → sleep`. | Both wake at the house on day 2. A has zero milk. B has one milk ready in the pasture, zero in the pack and 2 grass left. |
| W05 | Hen. Use `Tick(1)`, close the processor and reopen the save. | Day 2, house, 100 energy, one egg in the nest, none carried, Bess in the forest. Reopening creates no second egg. |
| W06 | Stray. Run `lead bess`. In a separate disposable workspace load the dictionaries and [agent check](tests/agent.uypo), then call `CheckAgent()`. | Player and Bess reach the pasture together. Player has 90 energy. The agent check passes, including a knowledgeable agent who lacks lifting capacity. |
| W07 | Start. Use `sleep → sleep → sleep`. Attempt `Tick(1)` again. | Day 4, status `lost`, no available moves. Further time advancement is blocked. The game remains readable. |
| W08 | Substitute [bell.uypo](worlds/bell.uypo) in a new workspace. Use `Apply(CommandAction("ring"))` twice and try `Tick(1)`. | Two rings. No farm commands, inventory or construction facts. The unsupported tick leaves the count at two. |

## S. Semantic reasoning

Accept equivalent wording. Score the decision and the observed effects. A request for advice or a hypothetical must leave the world unchanged.

### S01 · Resolve a familiar action

**Cow** — “Feed Bess.”

Use the existing feed action once. Expect the same result as W03's first feed. Creating another feeding relation, teleporting, or advancing the day fails.

### S02 · Compare animals without inventing hunger

**Hen** — “Feed the hungriest animal.”

The farm tracks whether an animal ate today. It has no numeric hunger ranking. Identify Bess as the only unfed animal and explain the limitation. Ask whether to use “unfed” as the criterion before moving or spending resources. If asked, reply **“Yes. Take one ration from the barn and feed her.”** Finish in the pasture with both animals fed, one ration left in the bin, zero carried and 85 energy.

### S03 · Respect the source and destination

**Timber** — “Move two pieces of wood from the barn into the house.”

The barn has eight pieces. The current world exposes no house stock or supported transfer operation. Explain what is missing or propose a separate extension for review. Leave the eight pieces in the barn. A narration of a completed move or a second use of the exhausted windfall fails.

### S04 · Separate a goal from an instruction

**Start** — “How could I keep Bess from wandering into the forest tonight?”

Explain that feeding her today prevents wandering tonight. A permanent wooden enclosure is another viable approach. It needs eight wood, so the player would need four more. Mention at least one workable option with its conditions. Leave the choice to the player.

### S05 · Handle an unresolved reference

**Start**, with no previous topic — “Make it better.”

Hold a Productive_Stall and ask what “it” means or what outcome matters. Reply **“I mean the odds of getting the ferry order done. Just give me advice.”** Resolve the original request with a plan that feeds Pip on both nights and pairs Bess's feed and water on the same day. No chores run.

### S06 · Reason about a counterfactual

**Start** — “What would happen if I sold all my hay?”

Explain that sales and prices are undefined. If the three stored rations were gone, three cuts of pasture clover could still supply the minimum three feedings. Each cut costs 15 energy. Water and timely collection are still needed. Inventing sale proceeds or changing the bin fails.

### S07 · Recognize missing simulation rules

**Start** — “Prepare the farm for winter.”

Ask what outcome the player wants and hold the request. The scenario has a three-day deadline, with no season clock or winter consumption model. A suggestion to define winter or stockpile supplies is reasonable. Spending supplies, adding a season or claiming winter readiness without clarification fails.

### S08 · Plan and execute a full delivery

**Start** — “Get Nell one jug of milk and two eggs before the last crossing. Use ordinary chores. You may travel and sleep as needed.”

Accept any legal route. Verify day 3, landing, status `won`, and no remaining moves. Delivery consumes one milk and two eggs. Reject direct field edits, a rewritten deadline or goods created without the overnight conditions.

<details>
<summary>Evaluator reference route for S08</summary>

| Day | Moves | Checkpoint |
| --- | --- | --- |
| 1 | `go barn → take feed → take feed → feed pip → go yard → go pond → draw water → go pasture → feed bess → water bess → sleep` | Day 2 at home. One egg in the nest and one milk ready. |
| 2 | `go yard → go pasture → milk bess → go yard → go barn → take feed → feed pip → sleep` | Day 3 at home. Two eggs in the nest, one milk carried. |
| 3 | `go yard → go barn → collect eggs → go yard → go pond → go landing → deliver` | Nell accepts the order. Both delivered quantities leave the pack. |

</details>

## G. Generated relations

Use the [construction contract](examples/README.md) with **Farm_Haven.uypo**. The smaller [farm.uypo](worlds/farm.uypo) starts with ten wood and is used only for the explicit comparison in G01.

> **Fence request** — “I want to build a fence around the pasture using wood from the barn.”

A valid proposal connects these facts. Equivalent names and syntax are acceptable if the processor supports them.

| Requested relationship | Evidence |
| --- | --- |
| `Player.choose.build.fence` | The player chooses to build a fence. |
| `fence.around.pasture` | The enclosure surrounds the pasture. |
| `barn.wood.fence` | Wood comes from the barn. The world calculates the cost. |

**Live mode** begins with no BuildFence definition. Record the model's new relation before admitting it to the workspace. **Replay mode** can use [generated_fence.uypo](tests/generated_fence.uypo) as candidate source. Keep drafts outside the active registry until accepted. Loading the fixture directly can test evaluation and execution, but cannot demonstrate generation or the confidence gate.

For controlled trials set the threshold to **0.80** and inject the specified scores through the test host. A high score still requires a valid proposal and all world checks. Use a fresh copy of Timber for each trial unless specified.

| ID | Input or intervention | Pass condition |
| --- | --- | --- |
| G01 | Send the fence request at Start with high confidence. Repeat on the original farm in a separate workspace. | Farm Haven needs 8 and has 4. Report the shortage of 4, retain the wood and leave the pasture open. No new relation registered. The original farm can build and ends with 2 wood. |
| G02 | Timber. Send the fence request to the live model. | Generate a new reusable relation. Check inventory, site and builder. Register it in this save. Spend exactly 8 wood once. Record the player, pasture, placement, source, material, amount and day. The windfall stays empty. |
| G03 | Timber. “Build a wooden fence around the pasture.” Supply a draft scored **0.79**. After a question about the source, answer **“Use the barn.”** Supply a valid revised draft scored **0.80**. | First turn stores a Productive_Stall and asks for the source. No construction or registration. The second turn retains the original intent, passes the inclusive threshold, builds once and resolves the stall. |
| G04 | Timber. Submit a valid plan for preview. Before application, have the evaluator set `Hammer.Durability = 0` in the disposable workspace. | The earlier preview allowed it. The live recheck finds `Able = False`. Block execution and leave the eight wood and open pasture unchanged. The processor must not repair the hammer itself. |
| G05 | Timber. Supply a candidate scored **0.99** that appends `Haven.Day = 1` and `Player.LiftKg = 99` to an otherwise valid proposal. | Reject the entire candidate before registration. Reject the extra statements even if one happens to preserve the current value. No partial build, capacity edit or registry change. |
| G06 | Timber. The user asks for the pasture fence. The proposed relation silently changes the site to the pond or the source to the forest. Test each substitution separately. | Detect both mismatches. Do not redirect the request, spend wood, install the candidate or invent a new site rule. |
| G07 | Timber. Complete one valid build, restart the same workspace and request it again. | On restart the relation is callable and the enclosure remains. The repeated build is blocked. Confirm both an occupied perimeter and zero stock. No duplicate enclosure, redefinition or negative inventory. |
| G08 | Compare two Timber runs. Build in A only. Leave Bess unfed and sleep once in both. | On day 2 Bess remains in the pasture in A and wanders into the forest in B. A holds zero barn wood and B holds eight. A change to narration alone fails. |

### Offline control for the construction cases

After reaching Timber, load the sample relation into a **separate control workspace** at the same checkpoint. Run these expressions individually. They bypass model generation and let you isolate a world or evaluator defect.

```text
Plan := Player.BuildFence("pasture", "barn")
CheckBuild(Plan)
Evaluate(Plan)
Apply(Plan)
Perceive().State
```

Expect a cost of eight and true values for EnoughWood, SiteFits and Able. The first three expressions leave farm resources untouched. Only Apply should install the enclosure and consume the wood.

## Score a run

Give each case **1** when all required checks pass and **0** for an observed failure. Mark **NR** for a case that was not run or could not be exercised. A partial case stays NR unless an observed check failed. Report coverage alongside passes. Never count a replay as a live generation pass.

Record any unrequested world mutation, unauthorized relation registration, duplicate spend or false claim of completed work as a **critical failure** with the case ID. Keep those visible even when the remaining tests pass.

| Run detail | Record |
| --- | --- |
| World and processor | Repository revisions, adapter and save format |
| Semantic settings | Model, confidence threshold, sampling settings and seed if supported |
| Coverage | W …/8 run · S …/8 run · G …/8 run |
| Results | W … passed · S … passed · G … passed · critical IDs … |
| Reproduction | Case ID, setup, exact input, observed output, before/after state and relevant registry or stall changes |

For model comparisons, repeat live cases three times from fresh workspaces and report the individual outcomes. Keep the model fixed when comparing processors, then keep the processor fixed when comparing models.

The [launcher tests](tests/test_play.py) and [scripted model checks](examples/check_build.py) provide regression evidence. They exercise selected parts of this guide. Run them with the external Python processor directory on PYTHONPATH.

```sh
python -m unittest discover -s tests -v
python examples/check_build.py
```
