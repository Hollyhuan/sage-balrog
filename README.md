# SAGE: Structured Abstraction and Goal-directed Execution

SAGE is an agent wrapper for [BALROG](https://github.com/balrog-ai/BALROG) that gives small open-weight language models a persistent world model, a hierarchical plan, and loop-aware feedback. The underlying LLM is frozen; all improvements come from how observations are stored, compressed, and fed back to the model at each step.

On the BALROG LLM track, SAGE is evaluated with `Qwen/Qwen2.5-7B-Instruct` (4-bit weights), allowing a direct same-backbone comparison against the official `naive` zero-shot baseline (`Qwen-2.5-7B-it`, 7.80% average progress).

## Why small LLMs struggle on BALROG

Inspecting the official 7B baseline trajectories shows four recurring failure modes:

1. **Lost spatial context.** Observations in BabyAI and Baba Is You are egocentric (`2 steps left and 1 step forward`). Once old turns scroll out of a 16-message window, the model forgets where walls, doors, keys, and rule words are.
2. **Revisiting the same rooms.** In TextWorld (`coin_collector`), the baseline often alternates between two rooms (`go east`, `go west`) until the step limit.
3. **Drowning in noisy ASCII.** NetHack and MiniHack emit long strings of directional prose alongside an 80-column ASCII map. Small models repeatedly walk into walls or boulders, or try to climb up out of the first dungeon level.
4. **No subgoal tracking.** In Crafter, the baseline forgets to drink or eat and rarely follows the crafting order (wood → table → wood pickaxe → stone).

## How SAGE works

Each step runs three stages before the LLM outputs an action:

### 1. Persistent world-model memory (`sage/memory/`)

A lightweight parser updates a structured belief state from the **same observation stream the LLM sees** (no privileged environment state is accessed):

| Environment | Memory representation |
|---|---|
| BabyAI | Allocentric 2D grid: agent pose `(x, y, heading)`, walls, doors, keys, boxes, carried object |
| Baba Is You | Global coordinate map of objects and rule text blocks, plus the active ruleset |
| NetHack / MiniHack | Persistent explored ASCII map with coordinate rulers, `@` position, stairs `>`, Boxoban boulders/fountains, and game prompts |
| TextWorld | Room-and-exit graph: visited rooms, known connections, unexplored exits, notable items/containers per room |
| Crafter | Vitals (health, food, drink, energy), inventory deltas, nearby resources, survival alerts, and crafting milestones |

The compressed belief state replaces raw scrolling history, keeping prompts short (~1,000–1,800 tokens) even on step 1,500.

### 2. Hierarchical planning

- **Strategic step** (step 1, every 12 steps, or when a loop is detected): the LLM writes a 2–4 item plan grounded in the current belief state, then chooses an action.
- **Tactical steps**: the LLM sees the current observation, the world memory, and its active plan, and outputs a one-sentence `THOUGHT` plus a single `ACTION`.

### 3. Reflective execution and action validation

- SAGE hashes observations to detect when an action leaves the state unchanged or when the agent cycles through the same states. Blocked moves and loop warnings are injected into the next prompt.
- Output after `ACTION:` is matched against the environment's action space. If parsing fails, SAGE issues one short corrective prompt asking for the bare action string.

## Repository layout

```
sage/
├── agent.py            # Plan-act loop, history compression, action parsing & retry
├── eval.py             # `sage-eval` entry point: registers `agent.type=sage` into stock BALROG
├── prompts.py          # Output format instructions and environment action lists
└── memory/
    ├── base.py         # State-change detection, loop detection, event log
    ├── babyai.py       # Egocentric-to-allocentric grid mapper
    ├── babaisai.py     # Global object/rule coordinate mapper
    ├── nethack.py      # Persistent ASCII map, stairs/object locator, prompt detector
    ├── textworld.py    # Room graph and unexplored-exit tracker
    └── crafter.py      # Vitals, inventory, resource and crafting tracker
```

## Installation

Requires a working [BALROG](https://github.com/balrog-ai/BALROG) installation (`python=3.10` recommended).

```bash
git clone https://github.com/balrog-ai/BALROG.git
cd BALROG
pip install -e .
balrog-post-install

git clone https://github.com/Hollyhuan/sage-balrog.git
pip install --no-deps -e ./sage-balrog
```

On Apple Silicon (`arm64`), TextWorld's `setup.sh` only skips the x86 Inform7 installer when `uname -m` is `aarch64`. If the Inform7 DMG mount fails on an M-series Mac, change `[ "${ARCH}" != "aarch64" ]` in `TextWorld/setup.sh` to also check `arm64` before running `pip install -e .`.

## Reproducing the evaluation

SAGE plugs into unmodified BALROG via `sage-eval` (which registers `agent.type=sage`). All episode seeds, environment configs, logging, and scoring are handled by BALROG's stock `eval.py`.

### Option A: vLLM (Linux GPU)

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct --port 8080

export BALROG_ROOT=/path/to/BALROG
sage-eval \
  agent.type=sage \
  agent.max_image_history=0 \
  agent.max_text_history=16 \
  eval.num_workers=16 \
  client.client_name=vllm \
  client.model_id=Qwen/Qwen2.5-7B-Instruct \
  client.base_url=http://localhost:8080/v1 \
  client.generate_kwargs.temperature=0.0 \
  client.generate_kwargs.max_tokens=512
```

### Option B: MLX (Apple Silicon, used for our submission)

```bash
pip install mlx-lm==0.32.2
huggingface-cli download mlx-community/Qwen2.5-7B-Instruct-4bit --local-dir ./Qwen2.5-7B-Instruct-4bit

mlx_lm.server \
  --model "$PWD/Qwen2.5-7B-Instruct-4bit" \
  --host 127.0.0.1 --port 8080 \
  --decode-concurrency 16 \
  --prompt-concurrency 8 \
  --prompt-cache-size 24 \
  --prompt-cache-bytes 2500000000 \
  --max-tokens 128 \
  --temp 0.0

export BALROG_ROOT=/path/to/BALROG
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
sage-eval \
  agent.type=sage \
  agent.max_image_history=0 \
  agent.max_text_history=16 \
  eval.num_workers=16 \
  client.client_name=vllm \
  client.model_id="$PWD/Qwen2.5-7B-Instruct-4bit" \
  client.base_url=http://127.0.0.1:8080/v1 \
  client.generate_kwargs.temperature=0.0 \
  client.generate_kwargs.max_tokens=128
```

Note: in `mlx-lm` 0.32.x, `client.model_id` must match the `--model` path passed to `mlx_lm.server`; otherwise the server attempts to download the requested model ID from Hugging Face. Keep `--prompt-cache-bytes` around 2.5 GB or lower on 24 GB Macs so the GPU working set does not spill into swap.

To run a quick subset (e.g. 2 episodes of TextWorld), append `envs.names=textworld eval.num_episodes.textworld=2`.

## Results

Full BALROG LLM evaluation results and trajectories are available in our [BALROG leaderboard submission](https://github.com/balrog-ai/experiments).

## License

MIT
