"""Node offsets are bytes, so text before a node must not move its chunk."""

import pytest

from chunkhound.core.types.common import FileId, Language
from chunkhound.parsers.parser_factory import get_parser_factory

SOURCES = {
    Language.JSON: '{"note": "%s", "scripts": {"build": "make"}, "files": ["a", "b"]}',
    Language.TOML: '# %s\n[package]\nname = "demo"\n\n[[bin]]\npath = "run.py"\n',
    Language.VUE: """<!-- %s -->
<script setup lang="ts">
import { ref } from 'vue'
function increase() { return ref(1) }
</script>

<template>
  <button @click="increase">{{ label }}</button>
</template>

<style scoped lang="scss">
.button { color: red; }
</style>
""",
    Language.HCL: '# %s\nresource "a" "b" {\n  name = "c"\n}\n',
    Language.YAML: "# %s\na:\n  b: 1\nc: [1, 2]\n",
    Language.HTML: "<!-- %s -->\n<style>.a { top: 0 }</style>\n<section>b</section>",
    Language.SVELTE: "<!-- %s -->\n<script>\nfunction a() {}\n</script>\n<p>{b}</p>\n",
}


@pytest.mark.parametrize("language", SOURCES)
@pytest.mark.parametrize("text", ["é", "日", "😀"])
def test_chunks_do_not_depend_on_the_text_before_them(language, text):
    def chunks(repeated):
        parser = get_parser_factory().create_parser(language)
        source = SOURCES[language] % (repeated * 30)
        return [
            (
                chunk.symbol.replace(repeated, "x"),
                chunk.start_line,
                chunk.end_line,
                chunk.code.replace(repeated, "x"),
                chunk.metadata.get("vue_script_lang"),
            )
            for chunk in parser.parse_content(source, None, FileId(1))
        ]

    assert chunks(text) == chunks("x")
