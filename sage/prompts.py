FORMAT_GUIDE = """
How to play effectively:
1. Read WORLD MEMORY: it tracks your persistent map, coordinates, explored exits, and blocked moves.
2. Follow CURRENT PLAN. When asked to update it, list 2-4 concrete subgoals on one line.
3. Never repeat an action that was blocked or left the state unchanged. Prefer unexplored directions and progress toward the goal.
4. Keep THOUGHT to ONE short sentence.

Output format (strict):
THOUGHT: <one short sentence>
ACTION: <exact action string, nothing else>
""".strip()

PLAN_SUFFIX = """
Update your plan, then act. Reply in exactly this format:
PLAN: 1) <subgoal> 2) <subgoal> 3) <subgoal>
THOUGHT: <one short sentence>
ACTION: <exact action string>
""".strip()

TACTICAL_SUFFIX = """
Choose the best next action. Reply in exactly this format:
THOUGHT: <one short sentence>
ACTION: <exact action string>
""".strip()

RETRY_SUFFIX = """
Your previous reply was not a valid action.
Reply with ONLY the exact action string on one line, no quotes or punctuation.
""".strip()

VALID_ACTIONS = {
    "babyai": ["turn left", "turn right", "go forward", "pick up", "drop", "toggle"],
    "babaisai": ["idle", "up", "right", "down", "left"],
    "crafter": [
        "Noop", "Move West", "Move East", "Move North", "Move South", "Do", "Sleep",
        "Place Stone", "Place Table", "Place Furnace", "Place Plant",
        "Make Wood Pickaxe", "Make Stone Pickaxe", "Make Iron Pickaxe",
        "Make Wood Sword", "Make Stone Sword", "Make Iron Sword",
    ],
    "nethack_minihack": [
        "north", "east", "south", "west", "northeast", "southeast", "southwest", "northwest",
        "far north", "far east", "far south", "far west",
        "far northeast", "far southeast", "far southwest", "far northwest",
        "up", "down", "wait", "more", "apply", "close", "open", "eat", "force", "kick",
        "loot", "pickup", "pray", "puton", "quaff", "search", "zap",
    ],
    "nethack_nle": [
        "north", "east", "south", "west", "northeast", "southeast", "southwest", "northwest",
        "far north", "far east", "far south", "far west",
        "far northeast", "far southeast", "far southwest", "far northwest",
        "up", "down", "wait", "more", "annotate", "apply", "call", "cast", "close", "open",
        "dip", "drop", "droptype", "eat", "esc", "engrave", "enhance", "fire", "fight",
        "force", "inventory", "invoke", "jump", "kick", "look", "loot", "monster", "offer",
        "overview", "pay", "pickup", "pray", "puton", "quaff", "quiver", "read", "remove",
        "rub", "search", "swap", "takeoff", "takeoffall", "teleport", "throw", "travel",
        "twoweapon", "untrap", "wear", "wield", "wipe", "zap", "minus", "space", "apos",
    ] + [chr(c) for c in range(ord("a"), ord("z") + 1)] + [chr(c) for c in range(ord("A"), ord("Z") + 1)] + [str(i) for i in range(100)] + [f"{i:02d}" for i in range(100)],
}
