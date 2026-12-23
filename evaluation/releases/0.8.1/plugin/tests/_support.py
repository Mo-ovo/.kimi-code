import json
import shutil
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.controller import RunController
from runtime.inputs import build_input_manifest
from runtime.package import describe_plugin, sha256_file

FIXTURE_ROOT = PLUGIN_ROOT / "tests" / "fixtures" / "minimal-case"


def copy_fixture(destination):
    shutil.copytree(FIXTURE_ROOT, destination)
    return Path(destination)


def load_config(root):
    return json.loads((Path(root) / "case.json").read_text(encoding="utf-8"))


def create_run(root, budget_overrides=None):
    root = Path(root)
    config = load_config(root)
    if budget_overrides:
        config["budgets"].update(budget_overrides)
    manifest = build_input_manifest(root, config["case_id"])
    controller = RunController(root)
    state = controller.create(
        config,
        manifest,
        describe_plugin(PLUGIN_ROOT),
        sha256_file(root / "answer-book.json"),
    )
    return controller, state, manifest
