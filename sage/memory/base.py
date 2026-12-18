import hashlib
import re
from collections import Counter, deque


class BaseMemory:
    env_name = "generic"

    def __init__(self, instruction: str = ""):
        self.instruction = instruction
        self.step = 0
        self.prev_obs_text = None
        self.prev_action = None
        self._last_key = None
        self.failed_at_state = {}
        self.action_counts = Counter()
        self.recent_states = deque(maxlen=12)
        self.last_feedback = ""
        self.stagnant_steps = 0
        self.events = deque(maxlen=8)

    @staticmethod
    def _key(text: str) -> str:
        return hashlib.md5(text.strip().encode("utf-8", errors="ignore")).hexdigest()[:10]

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None) -> None:
        curr_key = self._key(obs_text)
        if prev_action is not None and self._last_key is not None:
            prev_key = self._last_key
            self.action_counts[prev_action.strip()] += 1
            if prev_key == curr_key:
                self.failed_at_state.setdefault(prev_key, Counter())[prev_action.strip()] += 1
                self.stagnant_steps += 1
                self.last_feedback = (
                    f"Your last action `{prev_action}` did not change the state. Do not repeat it in the same situation."
                )
            else:
                self.stagnant_steps = 0
                self.last_feedback = ""
        self._last_key = curr_key
        self.recent_states.append(curr_key)
        self.step += 1

    def is_looping(self) -> bool:
        if self.stagnant_steps >= 3:
            return True
        if len(self.recent_states) >= 8:
            tail = list(self.recent_states)[-8:]
            if len(set(tail)) <= 2:
                return True
            if tail[-4:] == tail[-8:-4]:
                return True
        most_common = self.action_counts.most_common(1)
        if most_common and self.step >= 10 and most_common[0][1] >= max(8, self.step * 0.6):
            return True
        return False

    def recent_action_summary(self, n: int = 5) -> str:
        if not self.action_counts:
            return "None yet."
        items = ", ".join(f"`{a}` ({c}x)" for a, c in self.action_counts.most_common(n))
        return f"Most frequent actions so far: {items}."

    def log_event(self, msg: str) -> None:
        if msg and (not self.events or self.events[-1] != msg):
            self.events.append(msg)

    def render(self, current_obs: str) -> str:
        parts = []
        if self.last_feedback:
            parts.append(f"Feedback: {self.last_feedback}")
        if self.is_looping():
            parts.append(
                "Warning: You appear to be repeating actions or revisiting the same states. "
                "Change your approach: pick an unexplored direction or a different interaction."
            )
        return "\n".join(parts)

    @staticmethod
    def strip_invalid_notice(text: str) -> tuple:
        m = re.search(r"Your previous output did not contain a valid action\. Defaulted to action: (.*?)\n", text)
        if m:
            cleaned = text.replace(m.group(0), "").lstrip()
            cleaned = re.sub(r"^Observation:\n", "", cleaned)
            return cleaned, m.group(1).strip()
        return text, None
