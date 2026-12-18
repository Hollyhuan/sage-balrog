import re
from collections import OrderedDict

from sage.memory.base import BaseMemory

DIRS = ["north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest", "up", "down"]
OPPOSITE = {
    "north": "south",
    "south": "north",
    "east": "west",
    "west": "east",
    "northeast": "southwest",
    "southwest": "northeast",
    "northwest": "southeast",
    "southeast": "northwest",
    "up": "down",
    "down": "up",
}


class TextWorldMemory(BaseMemory):
    env_name = "textworld"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        self.rooms = OrderedDict()
        self.current_room = None
        self.prev_room = None
        self.inventory = ""
        self.task = "generic"
        low = instruction.lower()
        if "coin" in low:
            self.task = "coin_collector"
        elif "cooking" in low or "recipe" in low or "meal" in low:
            self.task = "cooking"
        elif "treasure" in low:
            self.task = "treasure_hunter"

    @staticmethod
    def clean_obs(text: str) -> str:
        text = re.sub(r"\n>\s*-=[^\n]*$", "", text)
        text = re.sub(r"\n>\s*\d+/\d+\s*$", "", text)
        return text.strip()

    @staticmethod
    def parse_room_name(text: str):
        m = re.search(r"-=\s*(.+?)\s*=-", text)
        return m.group(1).strip() if m else None

    @staticmethod
    def parse_exits(text: str):
        exits = set()
        for m in re.finditer(
            r"(?:exit|exits|going|go|door|passageway|entranceway|path|way|leading)\s+(?:to\s+the\s+|to\s+)?((?:(?:north|south|east|west|up|down)(?:east|west)?(?:\s*,\s*|\s+and\s+|\s*))+)",
            text,
            re.IGNORECASE,
        ):
            chunk = m.group(1).lower()
            for d in DIRS:
                if re.search(rf"\b{d}\b", chunk):
                    exits.add(d)
        return exits

    def _ensure_room(self, name: str):
        if name not in self.rooms:
            self.rooms[name] = {"exits": {}, "seen_exits": set(), "visits": 0, "notes": []}
        return self.rooms[name]

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None):
        text = self.clean_obs(obs_text)
        super().update(text, prev_action, prev_obs_text)
        room = self.parse_room_name(text)
        if room is None and self.current_room is not None:
            room = self.current_room
        if room is None:
            room = f"location_{len(self.rooms) + 1}"

        if self.current_room != room:
            self.prev_room = self.current_room
            self.current_room = room
            info = self._ensure_room(room)
            info["visits"] += 1
            if prev_action and self.prev_room:
                m = re.match(r"(?:go\s+|walk\s+)?(north|south|east|west|northeast|northwest|southeast|southwest|up|down)", prev_action.strip(), re.I)
                if m:
                    d = m.group(1).lower()
                    prev_info = self._ensure_room(self.prev_room)
                    prev_info["exits"][d] = room
                    prev_info["seen_exits"].add(d)
                    info["exits"][OPPOSITE[d]] = self.prev_room
                    info["seen_exits"].add(OPPOSITE[d])
        else:
            self._ensure_room(room)

        info = self._ensure_room(room)
        for d in self.parse_exits(text):
            info["seen_exits"].add(d)

        if prev_action and prev_action.strip().lower() in ("inventory", "i"):
            self.inventory = re.sub(r"\s+", " ", text)[:200]

        for para in re.split(r"\n\s*\n", text):
            s = re.sub(r"\s+", " ", para).strip()
            if not s or s.startswith("-=") or "welcome" in s.lower() and "textworld" in s.lower():
                continue
            if len(s) < 220 and s not in info["notes"] and len(info["notes"]) < 8:
                info["notes"].append(s)

        if prev_action:
            low = text.lower()
            if "you take" in low or "you pick up" in low:
                self.log_event(f"Took: {prev_action} ({room})")
            elif "you unlock" in low or "you open" in low:
                self.log_event(f"{prev_action} ({room})")
            elif "recipe" in low or "ingredients" in low or "directions" in low:
                snippet = re.sub(r"\s+", " ", text)[:450]
                self.log_event(f"RECIPE: {snippet}")

    def render(self, current_obs: str) -> str:
        lines = ["Explored map:"]
        for name, info in self.rooms.items():
            known = ", ".join(f"{d}->{dest}" for d, dest in sorted(info["exits"].items()))
            unexplored = sorted(d for d in info["seen_exits"] if d not in info["exits"])
            tag = " (HERE)" if name == self.current_room else ""
            parts = [f"- {name}{tag}"]
            if known:
                parts.append(f"exits: {known}")
            if unexplored:
                parts.append(f"UNEXPLORED exits: {', '.join(unexplored)}")
            lines.append("; ".join(parts))
            for note in info["notes"][:3]:
                lines.append(f"    {note}")
        if self.inventory:
            lines.append(f"Last inventory: {self.inventory}")
        if self.events:
            for e in list(self.events)[-3:]:
                lines.append(f"* {e}")
        if self.task == "coin_collector":
            lines.append("Hint: Open closed doors/passageways (`open ...`), explore UNEXPLORED exits to find the coin, then `take coin`.")
        elif self.task == "cooking":
            lines.append("Hint: Find the kitchen/cookbook, `examine cookbook`, gather the exact listed ingredients, prepare as instructed (`slice`/`cook ... with stove/BBQ`), then `prepare meal` and `eat meal`.")
        elif self.task == "treasure_hunter":
            lines.append("Hint: Open closed doors/containers, explore UNEXPLORED exits, pick up valuables, and `insert <item> into <container>` at the goal location.")
        base = super().render(current_obs)
        if base:
            lines.append(base)
        return "\n".join(lines)
