import re

from sage.memory.base import BaseMemory

MOVES = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

OBJ_SYMBOLS = {
    "baba": "B",
    "wall": "#",
    "door": "D",
    "key": "K",
    "ball": "o",
    "flag": "F",
    "skull": "s",
    "rock": "r",
    "tile": ".",
    "grass": ",",
    "water": "~",
    "lava": "!",
}


class BabaIsAIMemory(BaseMemory):
    env_name = "babaisai"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        self.x, self.y = 0, 0
        self.rules = ""
        self.objects = {}
        self.you_objs = ["baba"]
        self.win_objs = []
        self.stop_objs = ["wall"]
        self.push_objs = []

    @staticmethod
    def _parse(obs_text: str):
        rules_part, _, obj_part = obs_text.partition("Objects on the map:")
        rules = rules_part.replace("Active rules:", "").strip()
        objs = []
        for line in obj_part.splitlines():
            line = line.strip()
            if not line:
                continue
            dx = dy = 0
            m = re.search(r"(\d+) steps? to the right", line)
            if m:
                dx = int(m.group(1))
            m = re.search(r"(\d+) steps? to the left", line)
            if m:
                dx = -int(m.group(1))
            m = re.search(r"(\d+) steps? down", line)
            if m:
                dy = int(m.group(1))
            m = re.search(r"(\d+) steps? up", line)
            if m:
                dy = -int(m.group(1))
            name = re.sub(r"\s+\d+ steps?.*$", "", line).strip()
            objs.append((dx, dy, name))
        return rules, objs

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None):
        super().update(obs_text, prev_action, prev_obs_text)
        rules, objs = self._parse(obs_text)
        you, win, stop, push = [], [], [], []
        for r in rules.splitlines():
            parts = r.strip().split()
            if len(parts) == 3 and parts[1] == "is":
                lhs, prop = parts[0], parts[2]
                if prop == "you":
                    you.append(lhs)
                elif prop == "win":
                    win.append(lhs)
                elif prop == "stop":
                    stop.append(lhs)
                elif prop == "push":
                    push.append(lhs)
        if you:
            self.you_objs = you
        self.win_objs = win
        self.stop_objs = stop
        self.push_objs = push

        if prev_action and prev_action.strip() in MOVES and prev_obs_text:
            _, prev_objs = self._parse(prev_obs_text)
            mvx, mvy = MOVES[prev_action.strip()]
            prev_set = {(dx, dy, n) for dx, dy, n in prev_objs if n.startswith("rule") or n == "wall"}
            curr_set = {(dx, dy, n) for dx, dy, n in objs if n.startswith("rule") or n == "wall"}
            shifted = {(dx + mvx, dy + mvy, n) for dx, dy, n in curr_set}
            if prev_set and len(prev_set & shifted) > len(prev_set & curr_set):
                self.x += mvx
                self.y += mvy
            elif prev_set and prev_set == curr_set:
                self.last_feedback = f"Moving `{prev_action}` was blocked (a STOP object without PUSH, or the map edge)."

        self.rules = rules
        board = {}
        for dx, dy, name in objs:
            board.setdefault((self.x + dx, self.y + dy), []).append(name)
        self.objects = board

    @staticmethod
    def _cell_symbols(names) -> str:
        words = [n[6:-1].upper()[:3] for n in names if n.startswith("rule `")]
        objs = [OBJ_SYMBOLS.get(n, n[:1].lower()) for n in names if not n.startswith("rule `")]
        syms = words + objs
        return "/".join(syms) if syms else "."

    def render(self, current_obs: str) -> str:
        if not self.objects:
            return ""
        xs = [p[0] for p in self.objects] + [self.x]
        ys = [p[1] for p in self.objects] + [self.y]
        x0, x1 = min(xs) - 1, max(xs) + 1
        y0, y1 = min(ys) - 1, max(ys) + 1
        header = "      " + "".join(f"{x:>4d}" for x in range(x0, x1 + 1))
        rows = [header]
        for y in range(y0, y1 + 1):
            cells = []
            for x in range(x0, x1 + 1):
                here = list(self.objects.get((x, y), []))
                if (x, y) == (self.x, self.y) and not any(n in self.you_objs for n in here):
                    here.insert(0, "@")
                cells.append(f"{self._cell_symbols(here):>4s}")
            rows.append(f"y={y:>3d} " + "".join(cells))
        key_coords = []
        for (gx, gy), names in sorted(self.objects.items()):
            for n in names:
                if not n.startswith("rule") and n not in ("wall",):
                    key_coords.append(f"{n}@({gx},{gy})")
        parts = [
            f"You ({'/'.join(self.you_objs)}) at (x={self.x}, y={self.y}). +x=right, +y=down.",
            f"Active rules:\n{self.rules}",
            "Map (UPPERCASE 3-letter = pushable rule word; @=you, #=wall, .=empty):\n" + "\n".join(rows),
            "Object coords: " + (", ".join(key_coords) or "none"),
        ]
        if not any(" is you" in r for r in self.rules.splitlines()):
            parts.insert(0, "URGENT: No `<X> is you` rule is active! You cannot move until you form a `<X> is you` rule.")
        base = super().render(current_obs)
        if base:
            parts.append(base)
        return "\n".join(parts)
