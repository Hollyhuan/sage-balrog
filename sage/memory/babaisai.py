import re

from sage.memory.base import BaseMemory

MOVES = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class BabaIsAIMemory(BaseMemory):
    env_name = "babaisai"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        self.x, self.y = 0, 0
        self.rules = ""
        self.objects = {}
        self.you_obj = "baba"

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
        for r in rules.splitlines():
            if r.strip().endswith("is you"):
                self.you_obj = r.strip().split()[0]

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
                self.last_feedback = f"Moving `{prev_action}` was blocked (STOP object or map edge)."

        self.rules = rules
        self.objects = {(self.x + dx, self.y + dy): name for dx, dy, name in objs}

    def _symbol(self, name: str) -> str:
        if name.startswith("rule `"):
            word = name[6:-1]
            return word[:3]
        return {"baba": "B", "wall": "#", "door": "D", "key": "K", "ball": "o"}.get(name, name[:1])

    def render(self, current_obs: str) -> str:
        if not self.objects:
            return ""
        xs = [p[0] for p in self.objects]
        ys = [p[1] for p in self.objects]
        x0, x1 = min(xs) - 1, max(xs) + 1
        y0, y1 = min(ys) - 1, max(ys) + 1
        header = "      " + "".join(f"{x:>4d}" for x in range(x0, x1 + 1))
        rows = [header]
        for y in range(y0, y1 + 1):
            cells = []
            for x in range(x0, x1 + 1):
                if (x, y) == (self.x, self.y) and self.you_obj not in [n for (ox, oy), n in self.objects.items() if (ox, oy) == (x, y)]:
                    cells.append(f"{'@':>4s}")
                elif (x, y) in self.objects:
                    cells.append(f"{self._symbol(self.objects[(x, y)]):>4s}")
                else:
                    cells.append(f"{'.':>4s}")
            rows.append(f"y={y:>3d} " + "".join(cells))
        coord_list = "; ".join(f"{n}@({gx},{gy})" for (gx, gy), n in sorted(self.objects.items()))
        parts = [
            f"You control `{self.you_obj}` at (x={self.x}, y={self.y}).",
            f"Active rules:\n{self.rules}",
            "Global map (rule words shown as 3-letter abbreviations, @ = you):\n" + "\n".join(rows),
            "Exact coordinates: " + coord_list,
        ]
        base = super().render(current_obs)
        if base:
            parts.append(base)
        return "\n".join(parts)
