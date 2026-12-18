import os
import runpy
import sys

from balrog.agents import AgentFactory
from balrog.client import create_llm_client
from balrog.prompt_builder import create_prompt_builder

from sage.agent import SAGEAgent

_original_create_agent = AgentFactory.create_agent


def _create_agent(self):
    if getattr(self.config.agent, "type", None) == "sage":
        return SAGEAgent(
            create_llm_client(self.config.client),
            create_prompt_builder(self.config.agent),
            config=self.config,
        )
    return _original_create_agent(self)


def main():
    AgentFactory.create_agent = _create_agent
    balrog_root = os.environ.get("BALROG_ROOT")
    if not balrog_root:
        import balrog

        balrog_root = os.path.dirname(os.path.dirname(os.path.abspath(balrog.__file__)))
    eval_py = os.path.join(balrog_root, "eval.py")
    if not os.path.exists(eval_py):
        raise FileNotFoundError(f"Set BALROG_ROOT to your BALROG clone (eval.py not found at {eval_py}).")
    cwd = os.getcwd()
    os.chdir(balrog_root)
    sys.path.insert(0, balrog_root)
    try:
        runpy.run_path(eval_py, run_name="__main__")
    finally:
        os.chdir(cwd)


if __name__ == "__main__":
    main()
