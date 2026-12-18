import re
from collections import Counter

from sage.memory.base import BaseMemory

DIRS_8 = {
    "north": (0, -1),
    "south": (0, 1),
    "west": (-1, 0),
    "east": (1, 0),
    "northeast": (1, -1),
    "northwest": (-1, -1),
    "southeast": (1, 1),
    "southwest": (-1, 1),
}

DIR_WORDS = (
    "northnortheast|northnorthwest|southsoutheast|southsouthwest|"
    "eastnortheast|eastsoutheast|westnorthwest|westsouthwest|"
    "northeast|northwest|southeast|southwest|north|south|east|west"
)


class NetHackMemory(BaseMemory):
    env_name = "nethack"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        low = instruction.lower()
        self.is_minihack = "minihack" in low
        self.is_boxoban = "boxoban" in low
        self.explored = {}
        self.pos = None
        self.message = ""
        self.status = ""
        self.depth = None
        self.move_failures = Counter()
        self.pending_prompt = None
        self.nearby = ""

    @staticmethod
    def _extract_section(text: str, name: str) -> str:
        m = re.search(rf"{name}:\n(.*?)(?=\n(?:message|language observation|cursor|map|inventory|statistics):|\Z)", text, re.S)
        return m.group(1).strip("\n") if m else ""

    @staticmethod
    def summarize_language(lang: str) -> str:
        seen = set()
        close = []
        unseen = []
        for line in lang.splitlines():
            line = line.strip()
            if not line or line in seen:
                continue
            seen.add(line)
            m = re.match(rf"(.+?)\s+(adjacent|very near|near|far)\s+((?:{DIR_WORDS})(?:,\s*(?:{DIR_WORDS}))*(?:,?\s+and\s+(?:{DIR_WORDS}))*)", line)
            if not m:
                continue
            ent, dist, dirs = m.group(1), m.group(2), m.group(3)
            if dist in ("adjacent", "very near"):
                close.append(f"{ent} ({dist}: {dirs})")
            elif ent in ("dark area", "stairs down") and len(unseen) < 6:
                unseen.append(f"{ent} ({dist}: {dirs})")
        parts = []
        if close:
            parts.append("Close entities: " + "; ".join(close[:12]))
        if unseen:
            parts.append("Unexplored/stairs: " + "; ".join(unseen))
        return "\n".join(parts)

    @staticmethod
    def compact_obs(obs_text: str) -> str:
        msg = NetHackMemory._extract_section(obs_text, "message")
        lang = NetHackMemory._extract_section(obs_text, "language observation")
        out = []
        if msg.strip():
            out.append("Message: " + " ".join(msg.split()))
        summary = NetHackMemory.summarize_language(lang)
        if summary:
            out.append(summary)
        return "\n".join(out) if out else obs_text

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None, short_text: str = ""):
        super().update(obs_text + "\n" + short_text, prev_action, (prev_obs_text or ""))
        msg = self._extract_section(obs_text, "message")
        raw_map = self._extract_section(obs_text, "map")
        lang = self._extract_section(obs_text, "language observation")
        self.nearby = self.summarize_language(lang)

        old_pos = self.pos
        rows = raw_map.splitlines() if raw_map else []
        map_rows = [r for r in rows[:21]]
        status_rows = [r.strip() for r in rows[21:] if r.strip()]
        self.status = " | ".join(status_rows) if status_rows else short_text.strip()
        dlvl = re.search(r"Dlvl:(\d+)", self.status)
        if dlvl:
            new_depth = int(dlvl.group(1))
            if self.depth != new_depth:
                if self.depth is not None:
                    self.log_event(f"Reached dungeon level {new_depth}")
                    self.explored.clear()
                self.depth = new_depth

        agent_pos = None
        for r, line in enumerate(map_rows):
            c = line.find("@")
            if c != -1:
                agent_pos = (c, r)
                break
        if agent_pos is not None:
            self.pos = agent_pos

        if prev_action and old_pos and self.pos:
            act = prev_action.strip()
            if act in DIRS_8 and old_pos == self.pos:
                dx, dy = DIRS_8[act]
                target = (old_pos[0] + dx, old_pos[1] + dy)
                self.move_failures[(self.pos, act)] += 1
                ch = self.explored.get(target, "?")
                self.last_feedback = f"`{act}` did not move you (tile `{ch}`: {' '.join(msg.split())[:90]})."

        for r, line in enumerate(map_rows):
            for c, ch in enumerate(line):
                if ch != " ":
                    self.explored[(c, r)] = ch
        if self.pos and self.pos not in self.explored:
            self.explored[self.pos] = "@"
        elif old_pos and self.pos and old_pos != self.pos and self.explored.get(old_pos) == "@":
            self.explored[old_pos] = "."

        self.message = " ".join(msg.split())
        low_msg = self.message.lower()
        self.pending_prompt = None
        if "[yn]" in low_msg or "(y/n)" in low_msg or "still climb?" in low_msg:
            self.pending_prompt = "Yes/No prompt detected. If asked to leave the dungeon / climb up on level 1, reply `n`."
        elif "what do you want to" in low_msg or "in what direction" in low_msg:
            self.pending_prompt = f"Game awaits a direct response to: `{self.message}`. Reply with the requested single letter or direction."

    def _render_local_map(self, radius_y: int = 7, radius_x: int = 18) -> str:
        if not self.pos or not self.explored:
            return ""
        px, py = self.pos
        x0, x1 = max(0, px - radius_x), min(79, px + radius_x)
        y0, y1 = max(0, py - radius_y), min(20, py + radius_y)
        if self.is_boxoban:
            xs = [p[0] for p in self.explored]
            ys = [p[1] for p in self.explored]
            x0, x1 = max(0, min(xs) - 1), min(79, max(xs) + 1)
            y0, y1 = max(0, min(ys) - 1), min(20, max(ys) + 1)
        tens = "     " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1))
        ones = "     " + "".join(str(x % 10) for x in range(x0, x1 + 1))
        lines = [tens, ones]
        for y in range(y0, y1 + 1):
            row = "".join(self.explored.get((x, y), " ") for x in range(x0, x1 + 1))
            lines.append(f"{y:>3d}  {row}")
        return "\n".join(lines)

    def render(self, current_obs: str) -> str:
        parts = []
        if self.pos:
            parts.append(f"You (`@`) at map (x={self.pos[0]}, y={self.pos[1]}). +x=east, +y=south.")
        if self.status:
            parts.append(f"Status: {self.status[:220]}")
        if self.nearby:
            parts.append(self.nearby)
        local_map = self._render_local_map()
        if local_map:
            parts.append("Persistent map (#=wall/corridor, .=floor, 0=boulder, {=fountain, >=down, <=up):\n" + local_map)
        if self.is_boxoban:
            boulders = sorted([p for p, ch in self.explored.items() if ch == "0"])
            fountains = sorted([p for p, ch in self.explored.items() if ch == "{"])
            parts.append(
                f"Boxoban: boulders `0` at {boulders}; fountains `{{` at {fountains}. "
                "Walk into a boulder to push it one tile; you cannot pull or push two boulders. "
                "Do not push a boulder into a corner or against a wall away from fountains. "
                "Position yourself on the opposite side of a boulder from the nearest fountain."
            )
        else:
            stairs_down = [p for p, ch in self.explored.items() if ch == ">"]
            if stairs_down:
                sx, sy = stairs_down[0]
                parts.append(f"Goal: stairs DOWN `>` at (x={sx}, y={sy}). Walk onto `>` then use `down`.")
            else:
                parts.append("Goal: find stairs DOWN `>` by exploring dark/unseen areas and corridors `#`, then step on it and use `down`.")
            if not self.is_minihack:
                parts.append("Tips: Never use `up` on Dlvl:1. Attack adjacent weak monsters (d, r, k, newt) by moving into them. Eat when hungry (`eat` then item letter).")
        if self.pending_prompt:
            parts.append(self.pending_prompt)
        blocked_here = [a for (p, a), _ in self.move_failures.items() if p == self.pos]
        if blocked_here:
            parts.append(f"Blocked moves from here: {', '.join(sorted(set(blocked_here)))}.")
        base = super().render(current_obs)
        if base:
            parts.append(base)
        return "\n".join(parts)
