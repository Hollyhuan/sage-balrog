import re

from sage.memory.base import BaseMemory

MOVE_VEC = {"Move North": (0, -1), "Move South": (0, 1), "Move West": (-1, 0), "Move East": (1, 0)}

TECH_TREE = [
    ("collect_wood", "Chop a tree: face a tree and repeat `Do` until you get wood."),
    ("place_table", "With >=2 wood, use `Place Table`."),
    ("make_wood_pickaxe", "Stand next to a table with >=1 wood and use `Make Wood Pickaxe`."),
    ("make_wood_sword", "Stand next to a table with >=1 wood and use `Make Wood Sword` (helps hunt cows/fight zombies)."),
    ("collect_stone", "With a wood pickaxe, face stone and repeat `Do`."),
    ("make_stone_pickaxe", "Near a table with wood + stone, use `Make Stone Pickaxe`."),
    ("make_stone_sword", "Near a table with wood + stone, use `Make Stone Sword`."),
    ("place_furnace", "With >=4 stone, use `Place Furnace`."),
    ("collect_coal", "With a stone pickaxe, face coal and repeat `Do`."),
    ("collect_iron", "With a stone pickaxe, face iron and repeat `Do`."),
    ("make_iron_pickaxe", "Near table + furnace with wood, coal, iron: `Make Iron Pickaxe`."),
    ("collect_diamond", "With an iron pickaxe, face diamond and repeat `Do`."),
]


class CrafterMemory(BaseMemory):
    env_name = "crafter"

    def __init__(self, instruction: str = ""):
        super().__init__(instruction)
        self.vitals = {}
        self.inventory = {}
        self.max_inventory = {}
        self.facing = ""
        self.nearby = {}
        self.resource_map = {}
        self.x, self.y = 0, 0
        self.placed_table = False
        self.placed_furnace = False

    @staticmethod
    def _parse_kv_block(text: str, header: str):
        out = {}
        m = re.search(rf"{header}:\n((?:- .*\n?)+)", text)
        if m:
            for line in m.group(1).splitlines():
                kv = re.match(r"-\s*([^:]+):\s*(\d+)", line.strip())
                if kv:
                    out[kv.group(1).strip()] = int(kv.group(2))
        return out

    def update(self, obs_text: str, prev_action: str = None, prev_obs_text: str = None, short_text: str = ""):
        super().update(obs_text + "\n" + short_text, prev_action, (prev_obs_text or "") + "\n" + short_text)
        self.vitals = self._parse_kv_block(short_text, "Your status")
        inv = self._parse_kv_block(short_text, "Your inventory")
        for k, v in inv.items():
            if v > self.max_inventory.get(k, 0):
                self.max_inventory[k] = v
                if k in ("wood", "stone", "coal", "iron", "diamond", "sapling"):
                    self.log_event(f"Collected {k} (total {v})")
                if "pickaxe" in k or "sword" in k:
                    self.log_event(f"Crafted {k}")
        self.inventory = inv

        fm = re.search(r"You face (.*?) at your front", obs_text)
        self.facing = fm.group(1).strip() if fm else "unknown"

        new_nearby = {}
        for line in obs_text.splitlines():
            m = re.match(r"-\s*([a-zA-Z ]+?)\s+(\d+) steps? to your ([a-z-]+)", line.strip())
            if m:
                item, dist, direction = m.group(1).strip(), int(m.group(2)), m.group(3).strip()
                new_nearby[item] = (dist, direction)
        self.nearby = new_nearby

        if prev_action:
            act = prev_action.strip()
            if act == "Place Table":
                self.placed_table = True
                self.log_event("Placed a table")
            elif act == "Place Furnace":
                self.placed_furnace = True
                self.log_event("Placed a furnace")

    def render(self, current_obs: str) -> str:
        alerts = []
        drink = self.vitals.get("drink", 9)
        food = self.vitals.get("food", 9)
        energy = self.vitals.get("energy", 9)
        health = self.vitals.get("health", 9)
        if drink <= 3:
            alerts.append(f"THIRST CRITICAL ({drink}/9): move toward water, face water, and use `Do` to drink immediately.")
        if food <= 3:
            alerts.append(f"HUNGER CRITICAL ({food}/9): hunt a cow (face it and repeat `Do`) or harvest a plant for food.")
        if energy <= 2:
            alerts.append(f"ENERGY LOW ({energy}/9): use `Sleep` to recover (make sure no zombie/skeleton is adjacent).")
        if health <= 4:
            alerts.append(f"HEALTH LOW ({health}/9): avoid zombies/skeletons; eat and sleep to regenerate.")

        next_steps = []
        if self.max_inventory.get("wood", 0) == 0:
            next_steps.append(TECH_TREE[0][1])
        elif not self.placed_table:
            next_steps.append(TECH_TREE[1][1])
        elif self.max_inventory.get("wood_pickaxe", 0) == 0:
            next_steps.append(TECH_TREE[2][1])
        elif self.max_inventory.get("wood_sword", 0) == 0:
            next_steps.append(TECH_TREE[3][1])
        elif self.max_inventory.get("stone", 0) == 0:
            next_steps.append(TECH_TREE[4][1])
        elif self.max_inventory.get("stone_pickaxe", 0) == 0:
            next_steps.append(TECH_TREE[5][1])
        elif not self.placed_furnace and self.max_inventory.get("stone", 0) >= 4:
            next_steps.append(TECH_TREE[7][1])
        elif self.max_inventory.get("coal", 0) == 0:
            next_steps.append(TECH_TREE[8][1])
        elif self.max_inventory.get("iron", 0) == 0:
            next_steps.append(TECH_TREE[9][1])
        elif self.max_inventory.get("iron_pickaxe", 0) == 0:
            next_steps.append(TECH_TREE[10][1])
        else:
            next_steps.append(TECH_TREE[11][1])

        if "drink" not in [a.split()[0].lower() for a in alerts] and "water" in self.nearby and drink <= 5:
            next_steps.insert(0, "Drink water soon: face the water and press `Do`.")

        parts = [
            f"Vitals: health={health}/9, food={food}/9, drink={drink}/9, energy={energy}/9.",
            f"Facing: {self.facing}. Nearby: " + (", ".join(f"{k} ({v[0]} steps {v[1]})" for k, v in self.nearby.items()) or "nothing"),
            f"Inventory: " + (", ".join(f"{k}={v}" for k, v in self.inventory.items()) or "empty"),
            "Suggested progression: " + " ".join(next_steps[:2]),
        ]
        if alerts:
            parts.insert(0, "SURVIVAL ALERTS:\n- " + "\n- ".join(alerts))
        if self.events:
            parts.append("Milestones: " + "; ".join(list(self.events)[-4:]))
        base = super().render(current_obs)
        if base:
            parts.append(base)
        return "\n".join(parts)
