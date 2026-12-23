# Project layout

- `firm/redteam-dd/`: Editable Kimi Code plugin source, including its commands, skills, agents, runtime, scripts, and tests.
- `demo/`: Synthetic client project used for end-to-end runs.
- `evaluation/dev/`: Synthetic cases and labels approved for development.
- `evaluation/held-out/`: Reserved cases and labels used only for frozen-candidate evaluation.
- `evaluation/releases/`: Archived plugin releases used for version binding and verified rollback.
- `docs/`: Course references, product design, architecture, and reviewed documentation.
- `evidence/`: Curated verification, recovery, review, and release evidence. Runtime logs do not belong here.
- `tools/`: Repository-level deployment, evaluation, and packaging tools.

Runtime state under `.redteam/` stays out of Git. Raw inputs and synthetic fixtures remain read-only during research runs.
