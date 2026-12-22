"""Tests for the names and kinds of C# definitions and top-level statements."""

import pytest

from chunkhound.core.types.common import ChunkType, FileId, Language
from chunkhound.parsers.parser_factory import get_parser_factory
from chunkhound.parsers.universal_engine import UniversalConcept


def extract(source, concept=UniversalConcept.DEFINITION):
    """Get the chunks of a concept before small ones are merged."""
    parser = get_parser_factory().create_parser(Language.CSHARP)
    root = parser.engine.parse_to_ast(source).root_node
    return parser.extractor.extract_concept(root, source.encode(), concept)


@pytest.mark.parametrize(
    "member, name, kind",
    [
        ("private readonly int _count = 1;", "_count", "field"),
        ("private int _x, _y;", "_x, _y", "field"),
        ("public event EventHandler Changed;", "Changed", "field"),
        ("public event EventHandler Custom { add { } remove { } }", "Custom", None),
        ("public int this[int i] => i;", "this[]", "property"),
        ("~Shape() { }", "~Shape", "method"),
        ("public static Shape operator +(Shape a, Shape b) => a;", "operator +", None),
        ("public static bool operator true(Shape a) => true;", "operator true", None),
        ("public static implicit operator int(Shape a) => 1;", "operator int", None),
        ("void IShape.Draw() { }", "Draw", "method"),
        ("public int Count { get; set; } = 5;", "Count", "property"),
    ],
)
def test_members_have_their_name(member, name, kind):
    chunks = extract(f"public class Shape {{\n    {member}\n}}\n")
    assert [chunk.name for chunk in chunks] == ["Shape", name]
    if kind:
        assert chunks[1].metadata["kind"] == kind


def test_modifiers_are_those_of_the_declaration():
    source = """
public abstract class Shape {
    private static readonly int Limit = 1;
    protected virtual void Draw() { }
}
"""
    modifiers = {c.name: c.metadata["modifiers"] for c in extract(source)}
    assert modifiers == {
        "Shape": ["public", "abstract"],
        "Limit": ["private", "static", "readonly"],
        "Draw": ["protected", "virtual"],
    }


def test_constants_have_name_value_and_type():
    source = """
class Limits {
    const int Min = 1, Max = 9;
    static readonly TimeSpan Wait = TimeSpan.FromSeconds(30);
    readonly int _size = 5;
    void Run() { const string Key = "k"; int local = 2; }
}
"""
    constants = [
        (constant["name"], constant["value"], constant["type"])
        for chunk in extract(source)
        for constant in chunk.metadata.get("constants", [])
    ]
    assert constants == [
        ("Min", "1", "int"),
        ("Max", "9", "int"),
        ("Wait", "30", "TimeSpan"),
        ("Key", '"k"', "string"),
    ]


def test_records_are_classes():
    parser = get_parser_factory().create_parser(Language.CSHARP)
    source = "public record Point(int X, int Y);\n"
    chunks = parser.parse_content(source, "Point.cs", FileId(1))
    types = {chunk.symbol: chunk.chunk_type for chunk in chunks}
    assert types["Point"] == ChunkType.CLASS


PROGRAM = """
using System;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.MapGet("/users", () => "all");
app.Use(async (context, next) => { await next(); });
if (app.Environment.IsDevelopment()) { app.UseSwagger(); }
await app.RunAsync();

static int Twice(int a) => a * 2;
"""


def test_top_level_statements():
    chunks = extract(PROGRAM)
    assert [(chunk.name, chunk.metadata["kind"]) for chunk in chunks] == [
        ("builder", "variable"),
        ("app", "variable"),
        ("Twice", "function"),
    ]
    statements = extract(PROGRAM, UniversalConcept.BLOCK)
    assert [chunk.name for chunk in statements] == [
        'app.MapGet("/users")',
        "app.Use",
        "statement_line_9",
        "app.RunAsync",
    ]


def test_top_level_statements_have_a_chunk():
    parser = get_parser_factory().create_parser(Language.CSHARP)
    chunks = parser.parse_content(PROGRAM, "Program.cs", FileId(1))
    blocks = "\n".join(c.code for c in chunks if c.chunk_type == ChunkType.BLOCK)
    assert 'app.MapGet("/users", () => "all");' in blocks
    assert "await app.RunAsync();" in blocks
