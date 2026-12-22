"""Tests for the definitions that the JavaScript and TypeScript mappings find."""

import pytest

from chunkhound.core.types.common import ChunkType, FileId, Language
from chunkhound.parsers.parser_factory import get_parser_factory
from chunkhound.parsers.universal_engine import UniversalConcept

TYPESCRIPT = [Language.TYPESCRIPT, Language.TSX]
JS_FAMILY = [Language.JAVASCRIPT, Language.JSX, *TYPESCRIPT]


def definitions(source, language):
    """Get name and kind of the definitions before small chunks are merged."""
    parser = get_parser_factory().create_parser(language)
    root = parser.engine.parse_to_ast(source).root_node
    chunks = parser.extractor.extract_concept(
        root, source.encode(), UniversalConcept.DEFINITION
    )
    return [(chunk.name, chunk.metadata["kind"]) for chunk in chunks]


@pytest.mark.parametrize("language", TYPESCRIPT)
@pytest.mark.parametrize("export", ["", "export ", "declare ", "export declare "])
@pytest.mark.parametrize(
    "source, name, kind",
    [
        ("interface User { id: number }", "User", "interface"),
        ("type Id = string | number;", "Id", "type_alias"),
        ("abstract class Shape { abstract area(): number }", "Shape", "class"),
        ("class Box<T> { items: T[] }", "Box", "class"),
        ("enum Color { Red }", "Color", "enum"),
        ("namespace Geo { }", "Geo", "namespace"),
        ("function read(path: string): void;", "read", "function"),
        ("let version: string;", "version", "variable"),
    ],
)
def test_typescript_declarations(language, export, source, name, kind):
    assert definitions(export + source, language) == [(name, kind)]


@pytest.mark.parametrize("language", TYPESCRIPT)
def test_typescript_ambient_modules(language):
    source = """
declare module "pkg/sub" { export function read(): void; }
declare global { interface Window { app: string } }
"""
    assert definitions(source, language) == [
        ("pkg/sub", "namespace"),
        ("read", "function"),
        ("global", "variable"),
        ("Window", "interface"),
    ]


@pytest.mark.parametrize("language", JS_FAMILY)
@pytest.mark.parametrize(
    "source, name, kind",
    [
        ("export function run() {}", "run", "function"),
        ("export default function run() {}", "run", "function"),
        ("export default class Box {}", "Box", "class"),
        ("export default class {}", "export_default", "class"),
        ("export default { a: 1 };", "export_default", "variable"),
        ("export const load = async () => 1;", "load", "function"),
        ("export const a = 1, b = 2;", "a, b", "variable"),
        ("export { a, b as c };", "export_a_b", "variable"),
        ("export * from './all';", "export_./all", "variable"),
        ("function* ids() { yield 1; }", "ids", "function"),
        ("const load = async () => 1;", "load", "function"),
        ("const router = express.Router();", "router", "variable"),
        ("const { a, b } = options();", "{ a, b }", "variable"),
        ("var self = this;", "self", "variable"),
        ("app.handle = function (req) { next(); };", "app.handle", "function"),
        ("Foo.prototype.bar = () => 1;", "Foo.prototype.bar", "function"),
        ("exports.run = function () {};", "exports.run", "function"),
        ("module.exports.run = run;", "module.exports.run", "variable"),
        ("exports = module.exports = create;", "module_exports", "variable"),
    ],
)
def test_top_level_declarations(language, source, name, kind):
    assert definitions(source, language) == [(name, kind)]


@pytest.mark.parametrize("language", JS_FAMILY)
def test_locals_are_definitions_only_with_a_literal(language):
    source = """
function run() {
  const limit = 60;
  const router = express.Router();
  router.handle = function () {};
}
"""
    assert definitions(source, language) == [("run", "function"), ("limit", "variable")]


@pytest.mark.parametrize("language", JS_FAMILY)
def test_require_is_not_a_definition(language):
    source = """
const fs = require("fs"), join = require("path").join;
const app = require("express")();
"""
    assert definitions(source, language) == [("app", "variable")]


@pytest.mark.parametrize("language", JS_FAMILY)
def test_module_in_an_iife_is_not_indexed_twice(language):
    library = "var Lib = (function () { function run() {} return { run }; })();"
    assert definitions(library, language) == [("run", "function")]
    value = "const id = (() => { return 1 + 1; })();"
    assert definitions(value, language) == [("id", "variable")]


@pytest.mark.parametrize("language", TYPESCRIPT)
def test_neighbours_of_another_kind_keep_their_name(language):
    source = """
interface Props { name: string }
type Id = string;
export function show(props: Props) { return props.name; }
const cache = new Map<Id, Props>();
"""
    parser = get_parser_factory().create_parser(language)
    chunks = parser.parse_content(source, "a.ts", FileId(1))
    assert [(chunk.symbol, chunk.chunk_type) for chunk in chunks] == [
        ("Props", ChunkType.INTERFACE),
        ("Id", ChunkType.TYPE_ALIAS),
        ("show", ChunkType.FUNCTION),
        ("cache", ChunkType.VARIABLE),
    ]
