"""Shared tree-sitter query fragments for JS-family mappings (JS/TS/JSX)."""

# Functions, classes and exports (any scope). A type may be written in a namespace
# or a function, so these are not limited to the top level.
DECLARATIONS = """
(function_declaration) @definition
(generator_function_declaration) @definition
(class_declaration) @definition
(export_statement) @definition
"""

TYPESCRIPT_DECLARATIONS = """
(abstract_class_declaration) @definition
(ambient_declaration) @definition
(enum_declaration) @definition
(function_signature) @definition
(interface_declaration) @definition
(internal_module) @definition
(module) @definition
(type_alias_declaration) @definition
"""

# Top-level variables and assignments, whatever their value
TOP_LEVEL_VARIABLES = """
(program
    [
        (lexical_declaration)
        (variable_declaration)
    ] @definition
)

; module.exports = ..., exports.name = ..., Name.prototype.method = ...
(program
    (expression_statement
        (assignment_expression) @definition
    )
)
"""

# const, let and var in any other scope, if they have a literal value
_LITERAL = """
    (variable_declarator
        name: (identifier)
        value: [
            (object) (array) (number) (string) (true) (false) (null) (undefined)
        ]
    ) @nested
"""
NESTED_LITERAL_VARIABLES = f"""
(lexical_declaration {_LITERAL}) @definition
(variable_declaration {_LITERAL}) @definition
"""

# Top-level ES imports (UniversalConcept.IMPORT)
TOP_LEVEL_IMPORTS = """
; Top-level import statements
(program
    (import_statement) @definition
)
"""

# Top-level call statements (UniversalConcept.BLOCK): describe/it/test, IIFEs,
# main(), app.listen(...), top-level await. Assignment statements are
# deliberately NOT captured; TOP_LEVEL_VARIABLES already owns those.
TOP_LEVEL_CALL_STATEMENTS = """
; Top-level call statements (incl. top-level await)
(program
    (expression_statement
        [
            (call_expression)
            (await_expression (call_expression))
        ]
    ) @definition
)
"""
