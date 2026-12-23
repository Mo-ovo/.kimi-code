from copy import deepcopy

from runtime.schemas import DEPTHS, DIMENSIONS, question_fingerprint, require_object, require_text


class TreeError(ValueError):
    pass


class InterrogationTree:
    def __init__(self, value=None):
        self.value = deepcopy(value) if value is not None else {"schema_version": "1.0", "nodes": []}
        if not isinstance(self.value.get("nodes"), list):
            raise TreeError("tree nodes must be an array")

    @property
    def nodes(self):
        return self.value["nodes"]

    def canonical_count(self):
        return sum(node.get("status") != "DUPLICATE" for node in self.nodes)

    def find(self, node_id):
        for node in self.nodes:
            if node["node_id"] == node_id:
                return node
        raise TreeError(f"Unknown node_id: {node_id}")

    def add_node(self, value):
        fields = (
            "node_id", "parent_id", "canonical_question", "question", "target", "dimension", "depth_level",
        )
        require_object(value, fields, "tree node")
        for field in ("node_id", "canonical_question", "question"):
            require_text(value, field)
        if any(node["node_id"] == value["node_id"] for node in self.nodes):
            raise TreeError(f"Duplicate node_id: {value['node_id']}")
        if value["dimension"] not in DIMENSIONS:
            raise TreeError(f"Invalid node dimension: {value['dimension']}")
        if value["depth_level"] not in DEPTHS:
            raise TreeError(f"Invalid node depth_level: {value['depth_level']}")
        if not self.nodes and value["parent_id"] is not None:
            raise TreeError("The root node must have parent_id=null")
        if self.nodes:
            if value["parent_id"] is None:
                raise TreeError("Only one root node is allowed")
            self.find(value["parent_id"])
        fingerprint = question_fingerprint(value["canonical_question"], value["target"])
        canonical = next((node for node in self.nodes if node["question_fingerprint"] == fingerprint), None)
        node = {
            **deepcopy(value),
            "answer": value.get("answer"),
            "evidence_refs": list(value.get("evidence_refs", [])),
            "assertions": list(value.get("assertions", [])),
            "verdict": value.get("verdict", "PENDING"),
            "severity": value.get("severity"),
            "children": [],
            "question_fingerprint": fingerprint,
            "status": "DUPLICATE" if canonical else "PENDING",
            "canonical_node_id": canonical["node_id"] if canonical else None,
        }
        if self.nodes:
            self.find(value["parent_id"]).setdefault("children", []).append(value["node_id"])
        self.nodes.append(node)
        return {"node": deepcopy(node), "canonical_node_id": canonical["node_id"] if canonical else node["node_id"], "is_duplicate": canonical is not None}

    def schedulable_nodes(self):
        return [deepcopy(node) for node in self.nodes if node["status"] == "PENDING" and node["canonical_node_id"] is None]

    def to_dict(self):
        return deepcopy(self.value)
