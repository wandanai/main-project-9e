@AGENTS.md

## Claude Code workflow

- Create a dedicated `claude/<topic>` branch for each task and open a pull request instead of editing v0's active branch.
- Before changing a file, check whether it has uncommitted changes from another collaborator. Never discard or silently replace them.
- When changing school facts, update `school_facts.py` first and regenerate the directory; do not edit generated directory content by hand.
- Report tests run and any checks blocked by missing Ollama or other local services. Do not describe `index.py --dry` as a completed vector-index build.
