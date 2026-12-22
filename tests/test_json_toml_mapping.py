"""Tests for the names and metadata of JSON and TOML chunks."""

from chunkhound.core.types.common import ChunkType, FileId, Language
from chunkhound.parsers.parser_factory import get_parser_factory
from chunkhound.parsers.universal_engine import UniversalConcept

JSON = """{
  "name": "demo",
  "private": true,
  "scripts": {"build": "make", "test": null},
  "files": ["a", {"path": "b"}]
}
"""

TOML = """title = "demo"

[project]
name = "x"
authors = [{name = "Ann"}]

[tool."my tool".lint]
limit = 1.5

[[bin]]
path = "a.rs"

[[bin]]
path = "b.rs"
"""


def extract(source, language, concept=UniversalConcept.DEFINITION):
    """Get the chunks of a concept before small ones are merged."""
    parser = get_parser_factory().create_parser(language)
    root = parser.engine.parse_to_ast(source).root_node
    return parser.extractor.extract_concept(root, source.encode(), concept)


def constants(source, language):
    return {
        constant["name"]: constant["value"]
        for chunk in extract(source, language)
        for constant in chunk.metadata.get("constants", [])
    }


def test_json_names_are_key_paths():
    assert [chunk.name for chunk in extract(JSON, Language.JSON)] == [
        "name",
        "private",
        "scripts",
        "scripts.build",
        "scripts.test",
        "files",
        "files[1].path",
    ]
    blocks = extract(JSON, Language.JSON, UniversalConcept.BLOCK)
    assert [block.name for block in blocks] == [
        "object_block",
        "scripts",
        "files",
        "files[1]",
    ]


def test_json_metadata_is_that_of_the_entry():
    chunks = {chunk.name: chunk for chunk in extract(JSON, Language.JSON)}
    assert chunks["private"].metadata["json_type"] == "boolean"
    assert chunks["scripts"].metadata["json_type"] == "object"
    assert chunks["scripts"].metadata["key_count"] == 2
    assert chunks["files"].metadata["item_count"] == 2
    assert constants(JSON, Language.JSON) == {
        "name": "demo",
        "private": "True",
        "scripts.build": "make",
        "files[1].path": "b",
    }


def test_json_with_comments_keeps_its_names():
    source = '{\n  // for the editor\n  "strict": true, "paths": {"@": "src"},\n}\n'
    names = [chunk.name for chunk in extract(source, Language.JSON)]
    assert names == ["strict", "paths", "paths.@"]


def test_json_entries_are_key_values():
    parser = get_parser_factory().create_parser(Language.JSON)
    chunks = parser.parse_content(JSON, "package.json", FileId(1))
    types = {chunk.symbol: chunk.chunk_type for chunk in chunks}
    assert types["name"] == ChunkType.KEY_VALUE


def test_toml_names_are_full_keys():
    assert [chunk.name for chunk in extract(TOML, Language.TOML)] == [
        "title",
        "project",
        "project.name",
        "project.authors",
        "project.authors[0].name",
        'tool."my tool".lint',
        'tool."my tool".lint.limit',
        "bin[0]",
        "bin[0].path",
        "bin[1]",
        "bin[1].path",
    ]


def test_toml_metadata_is_that_of_the_entry():
    chunks = {chunk.name: chunk for chunk in extract(TOML, Language.TOML)}
    assert chunks["project"].metadata["key_count"] == 2
    assert chunks["bin[1]"].metadata["kind"] == "table"
    assert constants(TOML, Language.TOML) == {
        "title": "demo",
        "project": "[table]",
        "project.name": "x",
        "project.authors[0].name": "Ann",
        'tool."my tool".lint': "[table]",
        'tool."my tool".lint.limit': "1.5",
        "bin[0]": "[array_table]",
        "bin[0].path": "a.rs",
        "bin[1]": "[array_table]",
        "bin[1].path": "b.rs",
    }


def test_a_chunk_does_not_carry_the_whole_file():
    marker = "only-in-the-last-entry"
    sources = {
        Language.JSON: f'{{"first": 1, "last": "{marker}"}}',
        Language.TOML: f'first = 1\nlast = "{marker}"\n',
    }
    for language, source in sources.items():
        first = extract(source, language)[0]
        assert first.name == "first"
        assert marker not in str(first.metadata)
