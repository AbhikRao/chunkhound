"""TOML language mapping for unified parser architecture.

This module provides TOML-specific parsing and extraction logic
for the universal concept system. Since tree-sitter-toml is not available,
it uses Python's built-in tomllib module with custom structure detection.
"""

import tomllib
from pathlib import Path
from typing import Any

from tree_sitter import Node

from chunkhound.core.types.common import Language
from chunkhound.parsers.mappings.base import MAX_CONSTANT_VALUE_LENGTH, BaseMapping
from chunkhound.parsers.universal_engine import UniversalConcept

_KEYS = ("bare_key", "quoted_key", "dotted_key")


class TomlMapping(BaseMapping):
    """TOML-specific mapping for universal concepts using built-in TOML parsing."""

    def __init__(self) -> None:
        """Initialize TOML mapping."""
        super().__init__(Language.TOML)

    # BaseMapping required methods
    def get_function_query(self) -> str:
        """Get tree-sitter query pattern for function definitions (not applicable to TOML)."""
        return ""

    def get_class_query(self) -> str:
        """Get tree-sitter query pattern for class definitions (not applicable to TOML)."""
        return ""

    def get_comment_query(self) -> str:
        """Get tree-sitter query pattern for comments (TOML supports comments but no tree-sitter)."""
        return ""

    def extract_function_name(self, node: Node | None, source: str) -> str:
        """Extract function name from a function definition node (not applicable to TOML)."""
        return ""

    def extract_class_name(self, node: Node | None, source: str) -> str:
        """Extract class name from a class definition node (not applicable to TOML)."""
        return ""

    # LanguageMapping protocol methods
    def get_query_for_concept(self, concept: UniversalConcept) -> str | None:
        """Get tree-sitter query for universal concept in TOML.

        Returns valid tree-sitter queries that work with tree-sitter-toml grammar.
        """
        if concept == UniversalConcept.DEFINITION:
            return """
                (table) @definition
                (table_array_element) @definition
                (pair) @definition
            """

        elif concept == UniversalConcept.BLOCK:
            # Every value belongs to a pair
            return ""

        elif concept == UniversalConcept.STRUCTURE:
            # No document-level captures - let cAST handle structure
            return ""

        elif concept == UniversalConcept.COMMENT:
            # Match TOML comments
            return """
                (comment) @definition
            """

        elif concept == UniversalConcept.IMPORT:
            # TOML doesn't have imports, but we provide empty query for consistency
            return ""

        else:
            return None

    def extract_name(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> str:
        """Extract name from captures for this concept."""

        node = captures["definition"]
        if concept == UniversalConcept.COMMENT:
            return f"comment_line_{node.start_point[0] + 1}"
        return self._key_path(node, content)

    def _key_path(self, node: Node, content: bytes) -> str:
        """Get the full key of a table or pair, like ``tool.ruff.line-length``.

        An element of an array of tables has its position: ``bin[0].name``.
        """
        path = ""
        current: Node | None = node
        while current is not None and current.parent is not None:
            step = ""
            if current.type in ("pair", "table", "table_array_element"):
                step = self._key(current, content)
            if current.type == "table_array_element":
                index = 0
                previous = current.prev_named_sibling
                while previous is not None:
                    index += (
                        previous.type == "table_array_element"
                        and self._key(previous, content) == step
                    )
                    previous = previous.prev_named_sibling
                step = f"{step}[{index}]"
            elif current.parent.type == "array":
                step = f"[{current.parent.named_children.index(current)}]"
            if step:
                separator = "." if path and not path.startswith("[") else ""
                path = f"{step}{separator}{path}"
            current = current.parent
        return path

    def _key(self, node: Node, content: bytes) -> str:
        """Get the key as written in a table header or before the equals sign."""
        key = next((c for c in node.named_children if c.type in _KEYS), None)
        return self.get_node_text(key, content).strip()

    def extract_content(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> str:
        """Extract content from captures for this concept.

        Extracts only the matched node's content to avoid duplication.
        """
        # Extract only the specific captured node's content
        def_node = captures.get("definition") or (
            list(captures.values())[0] if captures else None
        )
        if not def_node:
            return ""

        # Return only the matched node's text, not the entire file
        return content.decode("utf-8")[def_node.start_byte : def_node.end_byte]

    def extract_metadata(
        self, concept: UniversalConcept, captures: dict[str, Node], content: bytes
    ) -> dict[str, Any]:
        """Extract TOML-specific metadata."""

        node = captures["definition"]
        metadata: dict[str, Any] = {"node_type": node.type}

        if concept == UniversalConcept.DEFINITION:
            if node.type == "pair":
                metadata["kind"] = "mapping_pair"
                metadata["chunk_type_hint"] = "key_value"
                value = node.named_children[-1]
                metadata["value_type"] = value.type
            else:
                metadata["kind"] = "table"
                metadata["chunk_type_hint"] = "table"
                pairs = [c for c in node.named_children if c.type == "pair"]
                metadata["key_count"] = len(pairs)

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
        """Get the full key and value of a scalar, or the name of a table.

        Args:
            concept: The UniversalConcept being extracted
            captures: Tree-sitter query captures
            content: Source file content as bytes

        Returns:
            List of dicts with 'name' and 'value' keys, or None if not applicable
        """
        if concept != UniversalConcept.DEFINITION:
            return None

        node = captures["definition"]
        name = self._key_path(node, content)
        if node.type == "table":
            return [{"name": name, "value": "[table]"}]
        if node.type == "table_array_element":
            return [{"name": name, "value": "[array_table]"}]

        value_node = node.named_children[-1]
        if value_node.type not in ("string", "integer", "float", "boolean"):
            return None
        try:
            text = self.get_node_text(value_node, content)
            value = str(tomllib.loads(f"value = {text}")["value"])
        except tomllib.TOMLDecodeError:
            return None
        return [{"name": name, "value": value[:MAX_CONSTANT_VALUE_LENGTH]}]
