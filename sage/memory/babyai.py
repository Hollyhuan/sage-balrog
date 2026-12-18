import re

from sage.memory.base import BaseMemory

DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]
DIR_NAMES = ["North", "East", "South", "West"]
DIR_ARROWS = ["^", ">", "v", "<"]


class BabyAIMemory(BaseMemory):
    env_name = "babyai"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        m = re.search(r"Your goal is to (.+?)\.", instruction)
        self.mission = m.group(1) if m else instruction
        self.x, self.y, self.d = 0, 0, 0
        self.grid = {}
        self.carrying = None
        self.prev_visible = {}

    def _to_global(self, left: int, right: int, fwd: int, pos=None, heading=None):
        px, py = pos if pos else (self.x, self.y)
        hd = self.d if heading is None else heading
        fx, fy = DIRS[hd]
        rx, ry = DIRS[(hd + 1) % 4]
        dx = fwd * fx + (right - left) * rx
        dy = fwd * fy + (right - left) * ry
        return (px + dx, py + dy)

    @staticmethod
    def _parse_objects(obs_text: str):
        objs = {}
        for line in obs_text.splitlines():
            line = line.strip()
            if not line.startswith(("a ", "an ")):
                continue
            lm = re.search(r"(\d+) steps? left", line)
            rm = re.search(r"(\d+) steps? right", line)
            fm = re.search(r"(\d+) steps? forward", line)
            left = int(lm.group(1)) if lm else 0
            right = int(rm.group(1)) if rm else 0
            fwd = int(fm.group(1)) if fm else 0
            desc = re.sub(r"\s+\d+ steps?.*$", "", line)
            desc = re.sub(r"^(a|an)\s+", "", desc).strip()
            objs[(left, right, fwd)] = desc
        return objs

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None):
        super().update(obs_text, prev_action, prev_obs_text)
        visible = self._parse_objects(obs_text)

        if prev_action:
            act = prev_action.strip()
            if act == "turn left":
                self.d = (self.d - 1) % 4
            elif act == "turn right":
                self.d = (self.d + 1) % 4
            elif act == "go forward":
                moved = self._infer_forward_move(visible)
                if moved:
                    fx, fy = DIRS[self.d]
                    self.x += fx
                    self.y += fy
                else:
                    self.last_feedback = "`go forward` was blocked by an obstacle in front of you. Turn or interact (`toggle`/`pick up`) instead."
            elif act == "pick up":
                front = self._to_global(0, 0, 1)
                if front in self.grid and "wall" not in self.grid[front] and "door" not in self.grid[front]:
                    self.carrying = self.grid.pop(front)
                    self.log_event(f"Picked up {self.carrying}")
            elif act == "drop":
                if self.carrying:
                    front = self._to_global(0, 0, 1)
                    self.grid[front] = self.carrying
                    self.log_event(f"Dropped {self.carrying}")
                    self.carrying = None
            elif act == "toggle":
                front = self._to_global(0, 0, 1)
                old = self.grid.get(front, "")
                if "closed door" in old:
                    self.grid[front] = old.replace("closed door", "open door")
                    self.log_event("Opened a door")
                elif "locked door" in old:
                    if self.carrying and "key" in self.carrying:
                        self.grid[front] = old.replace("locked door", "open door")
                        self.carrying = None
                        self.log_event("Unlocked and opened a door with the key")

        self.grid[(self.x, self.y)] = "floor"
        for (left, right, fwd), desc in visible.items():
            g = self._to_global(left, right, fwd)
            self.grid[g] = desc
        self.prev_visible = visible

    def _infer_forward_move(self, visible) -> bool:
        front_desc = self.prev_visible.get((0, 0, 1), "")
        blocked_ahead = any(k in front_desc for k in ("wall", "closed door", "locked door", "box", "ball"))
        if not self.prev_visible or not visible:
            return not blocked_ahead
        fx, fy = DIRS[self.d]
        matches_stay, matches_move = 0, 0
        for (l, r, f), desc in self.prev_visible.items():
            if "wall" in desc:
                continue
            old_global = self._to_global(l, r, f)
            for (nl, nr, nf), ndesc in visible.items():
                if ndesc != desc:
                    continue
                stay_global = self._to_global(nl, nr, nf)
                move_global = self._to_global(nl, nr, nf, pos=(self.x + fx, self.y + fy))
                if stay_global == old_global:
                    matches_stay += 1
                if move_global == old_global:
                    matches_move += 1
        if matches_move != matches_stay:
            return matches_move > matches_stay
        return not blocked_ahead

    def _render_map(self) -> str:
        if not self.grid:
            return ""
        xs = [p[0] for p in self.grid]
        ys = [p[1] for p in self.grid]
        x0, x1 = max(min(xs), self.x - 8), min(max(xs), self.x + 8)
        y0, y1 = max(min(ys), self.y - 8), min(max(ys), self.y + 8)
        legend = {}
        rows = []
        for y in range(y0, y1 + 1):
            row = []
            for x in range(x0, x1 + 1):
                if (x, y) == (self.x, self.y):
                    row.append(DIR_ARROWS[self.d])
                    continue
                desc = self.grid.get((x, y))
                if desc is None:
                    row.append(" ")
                elif desc == "floor":
                    row.append(".")
                elif "wall" in desc:
                    row.append("#")
                else:
                    key = desc
                    if key not in legend:
                        color = ""
                        obj = desc
                        for c in ("red", "green", "blue", "purple", "yellow", "grey"):
                            if c in desc:
                                color = c[0].upper()
                                obj = desc.replace(c, "").strip()
                                break
                        sym = (obj[0].lower() if obj else "?")
                        if "open door" in desc:
                            sym = "/"
                        legend[key] = f"{sym}={color}:{obj}" if color else f"{sym}={obj}"
                    row.append(legend[key].split("=")[0])
            rows.append("".join(row))
        header = "Map (North=up, you=" + DIR_ARROWS[self.d] + "):"
        leg = " | ".join(sorted(set(legend.values())))
        return header + "\n" + "\n".join(rows) + ("\nLegend: " + leg if leg else "")

    def render(self, current_obs: str) -> str:
        objects = []
        for (gx, gy), desc in sorted(self.grid.items()):
            if desc in ("floor",) or "wall" in desc or (gx, gy) == (self.x, self.y):
                continue
            objects.append(f"{desc} at (x={gx}, y={gy})")
        parts = [
            f"Mission: {self.mission}",
            f"Pose: (x={self.x}, y={self.y}) facing {DIR_NAMES[self.d]}. Carrying: {self.carrying or 'nothing'}.",
            self._render_map(),
        ]
        if objects:
            parts.append("Known objects: " + "; ".join(objects[:16]))
        if self.events:
            parts.append("Events: " + "; ".join(list(self.events)[-3:]))
        base = super().render(current_obs)
        if base:
            parts.append(base)
        return "\n".join(p for p in parts if p)
