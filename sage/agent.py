import re
from collections import deque

from balrog.agents.base import BaseAgent
from balrog.prompt_builder.history import Message

from sage.memory.babaisai import BabaIsAIMemory
from sage.memory.babyai import BabyAIMemory
from sage.memory.base import BaseMemory
from sage.memory.crafter import CrafterMemory
from sage.memory.nethack import NetHackMemory
from sage.memory.textworld import TextWorldMemory
from sage.prompts import (
    FORMAT_GUIDE,
    PLAN_SUFFIX,
    RETRY_SUFFIX,
    TACTICAL_SUFFIX,
    VALID_ACTIONS,
)


def detect_env(instruction: str) -> str:
    low = instruction.lower()
    if "simple navigation game" in low or "babyai" in low:
        return "babyai"
    if "baba is you" in low:
        return "babaisai"
    if "crafter" in low:
        return "crafter"
    if "minihack" in low:
        return "minihack"
    if "nethack" in low:
        return "nle"
    if "textworld" in low:
        return "textworld"
    return "generic"


def make_memory(env_kind: str, instruction: str) -> BaseMemory:
    if env_kind == "babyai":
        return BabyAIMemory(instruction)
    if env_kind == "babaisai":
        return BabaIsAIMemory(instruction)
    if env_kind == "crafter":
        return CrafterMemory(instruction)
    if env_kind in ("minihack", "nle"):
        return NetHackMemory(instruction)
    if env_kind == "textworld":
        return TextWorldMemory(instruction)
    return BaseMemory(instruction)


def parse_prompt_actions(instruction: str):
    actions = []
    for m in re.finditer(r"^([A-Za-z][A-Za-z ]{0,22}):\s+\S", instruction, re.M):
        name = m.group(1).strip()
        if name.lower() in ("tip", "note", "goal", "play"):
            continue
        actions.append(name)
    return actions if len(actions) >= 4 else None


class SAGEAgent(BaseAgent):
    def __init__(self, client_factory, prompt_builder, config=None):
        super().__init__(client_factory, prompt_builder)
        self.client = client_factory()
        self.plan_interval = 12
        self.history_turns = 2
        self.reset()

    def reset(self):
        self.prompt_builder.reset()
        self.memory = None
        self.env_kind = "generic"
        self.task_actions = None
        self.plan = ""
        self.history = deque(maxlen=self.history_turns)
        self.prev_obs_text = None
        self.prev_short_text = ""
        self.system_prompt_sent = False

    def _ensure_memory(self):
        instruction = self.prompt_builder.system_prompt or ""
        kind = detect_env(instruction)
        if self.memory is None or kind != self.env_kind:
            self.env_kind = kind
            self.memory = make_memory(kind, instruction)
            self.task_actions = parse_prompt_actions(instruction) if kind in ("minihack", "nle", "crafter") else None

    def _valid_actions(self):
        if self.task_actions:
            return self.task_actions
        if self.env_kind == "minihack":
            return VALID_ACTIONS["nethack_minihack"]
        if self.env_kind == "nle":
            return VALID_ACTIONS["nethack_nle"]
        return VALID_ACTIONS.get(self.env_kind)

    def _parse_action(self, text: str):
        raw = text.strip()
        thought = raw
        pm = re.search(r"PLAN:\s*(.+?)(?=\nTHOUGHT:|\nACTION:|\Z)", raw, re.I | re.S)
        if pm:
            candidate = pm.group(1).strip()
            if candidate and candidate.lower() != "no changes to the plan.":
                self.plan = candidate
        tm = re.search(r"THOUGHT:\s*(.+?)(?=\nACTION:|\Z)", raw, re.I | re.S)
        if tm:
            thought = tm.group(1).strip()

        action = None
        matches = list(re.finditer(r"ACTION:\s*(.+)", raw, re.I))
        if matches:
            action = matches[-1].group(1).strip()
        else:
            lines = [l.strip() for l in raw.splitlines() if l.strip()]
            if lines:
                action = lines[-1]
        if not action:
            return None, thought

        action = action.strip("`*_\"' ")
        action = re.sub(r"\s+#.*$", "", action).strip()
        if action.endswith(".") and not re.match(r"^\d+\.$", action):
            action = action[:-1].strip()

        valid = self._valid_actions()
        if valid:
            if action in valid:
                return action, thought
            low_map = {v.lower(): v for v in valid}
            if action.lower() in low_map:
                return low_map[action.lower()], thought
            if action.lower().startswith("move ") and action[5:].lower() in low_map:
                return low_map[action[5:].lower()], thought
            for line in raw.splitlines():
                cleaned = line.strip().strip("`*_\"' .")
                if cleaned.lower() in low_map:
                    return low_map[cleaned.lower()], thought
            contained = [v for v in valid if len(v) > 3 and re.search(rf"\b{re.escape(v.lower())}\b", action.lower())]
            if len(contained) == 1:
                return contained[0], thought
            return action, thought

        return action, thought

    def _compact_obs(self, obs_text: str) -> str:
        if isinstance(self.memory, NetHackMemory):
            return NetHackMemory.compact_obs(obs_text)
        if isinstance(self.memory, BabaIsAIMemory):
            return "See WORLD MEMORY for the global map, rule words, and object coordinates."
        return obs_text

    def _build_messages(self, obs_text: str, short_text: str, image, need_plan: bool):
        instruction = self.prompt_builder.system_prompt or ""
        valid = self._valid_actions()
        act_hint = ""
        if valid and len(valid) <= 40:
            act_hint = "\nValid actions: " + ", ".join(f"`{a}`" for a in valid) + "\n"

        messages = [
            Message(role="system", content=instruction + "\n\n" + act_hint + FORMAT_GUIDE),
            Message(
                role="user",
                content="Start the episode. Use WORLD MEMORY, follow your plan, and reply with THOUGHT and ACTION.",
            ),
            Message(
                role="assistant",
                content="Understood. I will reply with THOUGHT and ACTION.",
            ),
        ]
        for past_obs, past_reply in self.history:
            messages.append(Message(role="user", content=past_obs))
            messages.append(Message(role="assistant", content=past_reply))

        memory_text = self.memory.render(obs_text)
        plan_text = f"CURRENT PLAN: {self.plan}" if self.plan else "CURRENT PLAN: None yet."
        suffix = PLAN_SUFFIX if need_plan else TACTICAL_SUFFIX
        compact_obs = self._compact_obs(obs_text)
        current_content = (
            f"Step {self.memory.step}\n"
            f"{plan_text}\n\n"
            f"WORLD MEMORY:\n{memory_text}\n\n"
            f"OBSERVATION:\n{compact_obs}"
        )
        if short_text and short_text not in obs_text and self.env_kind != "crafter":
            current_content += f"\n\nINVENTORY:\n{short_text}"
        if image is not None:
            current_content += "\n\n[Current visual observation attached.]"
        current_content += "\n\n" + suffix
        messages.append(Message(role="user", content=current_content, attachment=image))
        return messages, current_content

    def act(self, obs, prev_action=None):
        self._ensure_memory()
        obs_text = obs["text"].get("long_term_context", "")
        short_text = obs["text"].get("short_term_context", "")
        obs_text, invalid_default = self.memory.strip_invalid_notice(obs_text)

        effective_prev = prev_action if prev_action is not None else None
        if isinstance(self.memory, (NetHackMemory, CrafterMemory)):
            self.memory.update(obs_text, effective_prev, self.prev_obs_text, short_text=short_text)
        else:
            self.memory.update(obs_text, effective_prev, self.prev_obs_text)

        if invalid_default:
            self.memory.last_feedback = (
                f"Previous output was not a valid action (defaulted to `{invalid_default}`). Output the exact action after ACTION:."
            )

        need_plan = (not self.plan) or (self.memory.step % self.plan_interval == 0) or self.memory.is_looping()
        image = obs.get("image") if self.prompt_builder.max_image_history > 0 else None
        messages, _ = self._build_messages(obs_text, short_text, image, need_plan)

        response = self.client.generate(messages)
        total_in = response.input_tokens or 0
        total_out = response.output_tokens or 0
        action, thought = self._parse_action(response.completion)

        valid = self._valid_actions()
        if (not action) or (valid and action not in valid) or len(action) > 80:
            retry_msgs = messages + [
                Message(role="assistant", content=response.completion[:400]),
                Message(role="user", content=RETRY_SUFFIX + (("\nValid actions: " + ", ".join(valid)) if valid and len(valid) <= 40 else "")),
            ]
            retry_resp = self.client.generate(retry_msgs)
            total_in += retry_resp.input_tokens or 0
            total_out += retry_resp.output_tokens or 0
            retry_action, retry_thought = self._parse_action(retry_resp.completion)
            if retry_action and ((valid and retry_action in valid) or (not valid and len(retry_action) < 80)):
                action = retry_action
                if retry_thought:
                    thought = retry_thought
            elif not action:
                action = retry_resp.completion.strip().splitlines()[0] if retry_resp.completion.strip() else "wait"

        reply_record = f"THOUGHT: {thought[:140]}\nACTION: {action}"
        brief_obs = re.sub(r"\s+", " ", obs_text)[:180]
        self.history.append((f"Obs: {brief_obs} -> {action}", reply_record))
        self.prev_obs_text = obs_text
        self.prev_short_text = short_text

        reasoning = (f"PLAN: {self.plan}\n" if need_plan and self.plan else "") + f"THOUGHT: {thought}"
        return response._replace(
            completion=action,
            input_tokens=total_in,
            output_tokens=total_out,
            reasoning=reasoning,
        )
