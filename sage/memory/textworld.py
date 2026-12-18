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
        self.task = "generic"
        low = instruction.lower()
        if "coin_collector" in low or "find the coin" in low:
            self.task = "coin_collector"
        elif "cooking" in low or "recipe" in low:
            self.task = "cooking"
        elif "treasure" in low or "target object" in low:
            self.task = "treasure_hunter"

    @staticmethod
    def parse_room_name(text: str):
        m = re.search(r"-=\s*(.+?)\s*=-", text)
        return m.group(1).strip() if m else None

    @staticmethod
    def parse_exits(text: str):
        exits = set()
        for m in re.finditer(
            r"(?:exit|exits|going|go|door|path|way|leading)\s+(?:to\s+the\s+|to\s+)?((?:(?:north|south|east|west|up|down)(?:east|west)?(?:\s*,\s*|\s+and\s+|\s*))+)",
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
        super().update(obs_text, prev_action, prev_obs_text)
        text = obs_text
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

        for sent in re.split(r"(?<=[.!?])\s+", text):
            s = sent.strip()
            if not s or s.startswith("-=") or "exit" in s.lower() and len(s) < 90:
                continue
            if re.search(r"\b(coin|closed|locked|key|keycard|cookbook|recipe|box|chest|safe|fridge|counter|table|stove|oven|bbq|knife|apple|potato|carrot|onion|pepper|meat|egg|flour|water)\b", s, re.I):
                if s not in info["notes"] and len(info["notes"]) < 8:
                    info["notes"].append(s)

        if prev_action:
            low = text.lower()
            if "you take" in low or "you pick up" in low:
                self.log_event(f"Picked up: {prev_action} (in {room})")
            elif "you unlock" in low:
                self.log_event(f"Unlocked: {prev_action} (in {room})")
            elif "you open" in low:
                self.log_event(f"Opened: {prev_action} (in {room})")
            elif "recipe" in low or "ingredients" in low:
                snippet = re.sub(r"\s+", " ", text)[:350]
                self.log_event(f"Recipe/goal info: {snippet}")

    def render(self, current_obs: str) -> str:
        lines = ["World memory (explored rooms and connections):"]
        for name, info in self.rooms.items():
            known = ", ".join(f"{d}->{dest}" for d, dest in sorted(info["exits"].items()))
            unexplored = sorted(d for d in info["seen_exits"] if d not in info["exits"])
            tag = " (HERE)" if name == self.current_room else ""
            parts = [f"- {name}{tag} [visited {info['visits']}x]"]
            if known:
                parts.append(f"exits: {known}")
            if unexplored:
                parts.append(f"UNEXPLORED exits: {', '.join(unexplored)}")
            lines.append("; ".join(parts))
            for note in info["notes"][:4]:
                lines.append(f"    note: {note}")
        if self.events:
            lines.append("Recent milestones:")
            for e in list(self.events)[-4:]:
                lines.append(f"- {e}")
        if self.task == "coin_collector":
            lines.append("Strategy hint: Systematically take UNEXPLORED exits to find the coin, then `take coin`. Do not revisit explored rooms unless backtracking toward an unexplored exit.")
        base = super().render(current_obs)
        if base:
            lines.append(base)
        return "\n".join(lines)
