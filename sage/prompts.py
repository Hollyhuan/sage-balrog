FORMAT_GUIDE = """
How to play effectively:
1. Use the WORLD MEMORY section: it tracks your persistent map, explored areas, objects, and blocked actions so you do not get lost or repeat mistakes.
2. Follow your CURRENT PLAN. When asked to update the plan, break the goal into 2-4 concrete subgoals.
3. Never repeat an action that just failed or left the state unchanged. If stuck, try a different direction, explore an unvisited path, or change your subgoal.
4. Keep your reasoning brief (1-2 sentences) and ground it in the current observation.

Respond in EXACTLY this format:
THOUGHT: <1-2 short sentences explaining your immediate next move>
ACTION: <the exact action to execute, nothing else>
""".strip()

PLAN_SUFFIX = """
Before acting, update your plan for this episode. Output these three lines in order:
PLAN: <numbered list of 2-4 short concrete subgoals on one line, e.g. 1) ... 2) ... 3) ...>
THOUGHT: <1-2 short sentences about the current step>
ACTION: <the exact action to execute>
""".strip()

TACTICAL_SUFFIX = """
Based on the current observation, world memory, and your plan, choose the single best next action.
Remember to output:
THOUGHT: <1-2 short sentences>
ACTION: <the exact action to execute>
""".strip()

RETRY_SUFFIX = """
Your previous reply could not be parsed into a valid game action.
Reply with ONLY the exact action string on a single line, with no explanation, quotes, or punctuation.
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
