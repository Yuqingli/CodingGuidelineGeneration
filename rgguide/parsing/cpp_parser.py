"""Tree-sitter based C++ parser wrapper."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter_cpp as tscpp
from tree_sitter import Language, Parser


@dataclass
class FunctionDecl:
    name: str
    return_type: str
    line: int
    is_virtual: bool = False
    is_override: bool = False


@dataclass
class ClassDecl:
    name: str
    line: int
    base_classes: list[str] = field(default_factory=list)
    is_struct: bool = False
    has_virtual_destructor: bool = False


@dataclass
class VariableDecl:
    name: str
    type_name: str
    line: int
    is_member: bool = False
    is_parameter: bool = False


@dataclass
class IncludeDirective:
    path: str
    line: int
    is_system: bool = False  # <...> vs "..."


@dataclass
class TryCatchBlock:
    line: int
    catch_types: list[str] = field(default_factory=list)


@dataclass
class NamespaceDecl:
    name: str
    line: int


@dataclass
class ParseResult:
    """Parsed AST data from a C++ file."""

    file_path: Path
    functions: list[FunctionDecl] = field(default_factory=list)
    classes: list[ClassDecl] = field(default_factory=list)
    variables: list[VariableDecl] = field(default_factory=list)
    includes: list[IncludeDirective] = field(default_factory=list)
    try_catches: list[TryCatchBlock] = field(default_factory=list)
    namespaces: list[NamespaceDecl] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)
    success: bool = True


class CppParser:
    """Wrapper around tree-sitter for C++ parsing."""

    def __init__(self):
        self._language = Language(tscpp.language())
        self._parser = Parser(self._language)

    def parse_file(self, file_path: Path) -> ParseResult:
        """Parse a C++ file and extract declarations."""
        result = ParseResult(file_path=file_path)

        try:
            content = file_path.read_bytes()
            tree = self._parser.parse(content)
        except Exception as e:
            result.success = False
            result.parse_errors.append(f"Failed to parse: {e}")
            return result

        root = tree.root_node
        self._extract_includes(root, content, result)
        self._extract_namespaces(root, content, result)
        self._extract_classes(root, content, result)
        self._extract_functions(root, content, result)
        self._extract_try_catches(root, content, result)

        return result

    def _node_text(self, node, content: bytes) -> str:
        return content[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

    def _extract_includes(self, root, content: bytes, result: ParseResult) -> None:
        """Extract #include directives."""
        for node in self._walk(root, "preproc_include"):
            path_node = node.child_by_field_name("path")
            if path_node:
                path_text = self._node_text(path_node, content)
                is_system = path_text.startswith("<")
                # Strip quotes/brackets
                path_clean = path_text.strip('<>"')
                result.includes.append(
                    IncludeDirective(
                        path=path_clean,
                        line=node.start_point[0] + 1,
                        is_system=is_system,
                    )
                )

    def _extract_namespaces(self, root, content: bytes, result: ParseResult) -> None:
        """Extract namespace declarations."""
        for node in self._walk(root, "namespace_definition"):
            name_node = node.child_by_field_name("name")
            if name_node:
                result.namespaces.append(
                    NamespaceDecl(
                        name=self._node_text(name_node, content),
                        line=node.start_point[0] + 1,
                    )
                )

    def _extract_classes(self, root, content: bytes, result: ParseResult) -> None:
        """Extract class/struct declarations."""
        for node_type in ("class_specifier", "struct_specifier"):
            for node in self._walk(root, node_type):
                name_node = node.child_by_field_name("name")
                if not name_node:
                    continue

                name = self._node_text(name_node, content)
                bases = []

                # Extract base classes
                for child in node.children:
                    if child.type == "base_class_clause":
                        for base in child.children:
                            if base.type == "type_identifier":
                                bases.append(self._node_text(base, content))

                result.classes.append(
                    ClassDecl(
                        name=name,
                        line=node.start_point[0] + 1,
                        base_classes=bases,
                        is_struct=(node_type == "struct_specifier"),
                    )
                )

    def _extract_functions(self, root, content: bytes, result: ParseResult) -> None:
        """Extract function declarations and definitions."""
        for node in self._walk(root, "function_definition"):
            declarator = node.child_by_field_name("declarator")
            if not declarator:
                continue

            # Get function name from declarator
            name = self._extract_function_name(declarator, content)
            if not name:
                continue

            # Get return type
            type_node = node.child_by_field_name("type")
            ret_type = self._node_text(type_node, content) if type_node else ""

            # Check for virtual/override
            full_text = self._node_text(node, content)
            is_virtual = "virtual " in full_text
            is_override = "override" in full_text

            result.functions.append(
                FunctionDecl(
                    name=name,
                    return_type=ret_type,
                    line=node.start_point[0] + 1,
                    is_virtual=is_virtual,
                    is_override=is_override,
                )
            )

    def _extract_function_name(self, declarator, content: bytes) -> str:
        """Extract the function name from a declarator node."""
        # Handle qualified names (Class::method)
        for child in declarator.children:
            if child.type in ("identifier", "field_identifier", "destructor_name"):
                return self._node_text(child, content)
            if child.type == "qualified_identifier":
                return self._node_text(child, content)
            if child.type == "function_declarator":
                return self._extract_function_name(child, content)
        return self._node_text(declarator, content).split("(")[0].strip()

    def _extract_try_catches(self, root, content: bytes, result: ParseResult) -> None:
        """Extract try/catch blocks."""
        for node in self._walk(root, "try_statement"):
            catch_types = []
            for child in node.children:
                if child.type == "catch_clause":
                    params = child.child_by_field_name("parameters")
                    if params:
                        catch_types.append(self._node_text(params, content))
            result.try_catches.append(
                TryCatchBlock(line=node.start_point[0] + 1, catch_types=catch_types)
            )

    def _walk(self, node, target_type: str):
        """Walk the AST and yield nodes of the given type."""
        if node.type == target_type:
            yield node
        for child in node.children:
            yield from self._walk(child, target_type)
