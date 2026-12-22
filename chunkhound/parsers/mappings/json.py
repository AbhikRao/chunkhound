"""JSON language mapping for unified parser architecture.

This module provides JSON-specific parsing and extraction logic
for the universal concept system. Since tree-sitter-json is not available,
it uses Python's built-in json module with custom structure detection.
"""

import json
from pathlib import Path
from typing import Any

from tree_sitter import Node

from chunkhound.core.types.common import Language
from chunkhound.parsers.mappings.base import MAX_CONSTANT_VALUE_LENGTH, BaseMapping
from chunkhound.parsers.universal_engine import UniversalConcept

_JSON_TYPES = {"true": "boolean", "false": "boolean"}


class JsonMapping(BaseMapping):
    """JSON-specific mapping for universal concepts using built-in JSON parsing."""

    def __init__(self) -> None:
        """Initialize JSON mapping."""
        super().__init__(Language.JSON)

    # BaseMapping required methods
    def get_function_query(self) -> str:
        """Get tree-sitter query pattern for function definitions (not applicable to JSON)."""
        return ""

    def get_class_query(self) -> str:
        """Get tree-sitter query pattern for class definitions (not applicable to JSON)."""
        return ""

    def get_comment_query(self) -> str:
        """Get tree-sitter query pattern for comments (JSON doesn't support comments)."""
        return ""

    def extract_function_name(self, node: Node | None, source: str) -> str:
        """Extract function name from a function definition node (not applicable to JSON)."""
        return ""

    def extract_class_name(self, node: Node | None, source: str) -> str:
        """Extract class name from a class definition node (not applicable to JSON)."""
        return ""

    # LanguageMapping protocol methods
    def get_query_for_concept(self, concept: UniversalConcept) -> str | None:
        """Get tree-sitter query for universal concept in JSON.

        Returns valid tree-sitter queries that work with tree-sitter-json grammar.
        """
        if concept == UniversalConcept.DEFINITION:
            return """
                (pair) @definition
            """

        elif concept == UniversalConcept.BLOCK:
            # Match small container structures
            return """
                (object) @definition
                
                (array) @definition
            """

        elif concept == UniversalConcept.STRUCTURE:
            # No document-level captures - let cAST handle structure
            return ""

        elif concept == UniversalConcept.COMMENT:
            # JSON doesn't have comments, but we provide empty query for consistency
            return ""

        elif concept == UniversalConcept.IMPORT:
            # JSON doesn't have imports, but we provide empty query for consistency
            return ""

        else:
            return None

    def extract_name(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> str:
        """Extract name from captures for this concept."""

        node = captures["definition"]
        if path := self._key_path(node, content):
            return path
        # The object or array that is the whole document
        return f"{node.type}_block"

    def _key_path(self, node: Node, content: bytes) -> str:
        """Get the path of keys to a node, like ``scripts.build`` or ``files[0]``."""
        path = ""
        current: Node | None = node
        while current is not None and (parent := current.parent) is not None:
            step = ""
            if current.type == "pair":
                key = current.child_by_field_name("key")
                step = self.get_node_text(key, content)[1:-1]
            elif parent.type == "array":
                step = f"[{parent.named_children.index(current)}]"
            if step:
                separator = "." if path and not path.startswith("[") else ""
                path = f"{step}{separator}{path}"
            current = parent
        return path

    def extract_content(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> str:
        """Extract content from captures for this concept."""

        # Get the specific node to extract
        def_node = (
            captures.get("definition") or captures.get("block") or captures.get("node")
        )
        if not def_node and captures:
            def_node = list(captures.values())[0]

        if not def_node:
            return ""

        # Decode source
        source = content.decode("utf-8")

        # Return ONLY this node's content, not the entire file
        # This allows cAST merging to work properly
        node_content = source[def_node.start_byte : def_node.end_byte]

        return node_content

    def extract_metadata(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> dict[str, Any]:
        """Extract JSON-specific metadata."""

        metadata: dict[str, Any] = {}
        value: Node | None = captures["definition"]

        if concept == UniversalConcept.DEFINITION:
            metadata["kind"] = "mapping_pair"
            metadata["chunk_type_hint"] = "key_value"
            value = captures["definition"].child_by_field_name("value")

        if value is None:
            return metadata

        metadata["json_type"] = _JSON_TYPES.get(value.type, value.type)
        if value.type == "object":
            keys = [child for child in value.named_children if child.type == "pair"]
            metadata["key_count"] = len(keys)
        elif value.type == "array":
            metadata["item_count"] = value.named_child_count

        return metadata

    def resolve_import_paths(
        self, import_text: str, base_dir: Path, source_file: Path
    ) -> list[Path]:
        """Data formats don't have imports."""
        return []

    def extract_constants(
        self,
        concept: Any,
        captures: dict[str, Any],
        content: bytes,
    ) -> list[dict[str, str]] | None:
        """Get the path and the value of a key with a scalar value.

        Args:
            concept: The UniversalConcept being extracted
            captures: Tree-sitter query captures
            content: Source file content as bytes

        Returns:
            List of dicts with 'name' and 'value' keys, or None if not applicable
        """
        if concept != UniversalConcept.DEFINITION:
            return None

        pair = captures["definition"]
        value_node = pair.child_by_field_name("value")
        if value_node is None or value_node.type in ("object", "array", "null"):
            return None

        try:
            value = str(json.loads(self.get_node_text(value_node, content)))
        except json.JSONDecodeError:
            return None
        name = self._key_path(pair, content)
        return [{"name": name, "value": value[:MAX_CONSTANT_VALUE_LENGTH]}]
