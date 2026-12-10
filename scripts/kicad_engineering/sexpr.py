"""Lossless-value S-expression AST. Unknown nodes and atom spelling survive edits.

Whitespace is normalized. Quoted strings remain distinguishable from atoms.
Comments are retained as AST nodes. No regular expressions modify design files.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Iterator
from .errors import EngineeringError


class Atom(str):
    pass


class Comment(str):
    pass


def node(tag: str, *values: Any) -> list:
    return [Atom(tag), *values]


def parse(text: str, specctra: bool = False) -> list:
    stack: list[list] = [[]]
    i = 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c == ';':
            j = text.find('\n', i)
            j = len(text) if j < 0 else j
            stack[-1].append(Comment(text[i:j]))
            i = j
        elif c == '(':
            new: list = []
            stack[-1].append(new)
            stack.append(new)
            if len(stack) > 512:
                raise EngineeringError('S-expression nesting exceeds 512')
            i += 1
        elif c == ')':
            if len(stack) == 1:
                raise EngineeringError('Unexpected closing parenthesis')
            stack.pop()
            i += 1
        elif c == '"':
            if specctra and stack[-1] == [Atom('string_quote')] and text[i+1:i+2] == ')':
                stack[-1].append(Atom('"'));i += 1;continue
            i += 1
            chars: list[str] = []
            while i < len(text) and text[i] != '"':
                if text[i] == '\\':
                    i += 1
                    if i >= len(text):
                        raise EngineeringError('Unterminated escape')
                    esc = text[i]
                    chars.append({'n':'\n','r':'\r','t':'\t','"':'"','\\':'\\'}.get(esc, '\\' + esc))
                else:
                    chars.append(text[i])
                i += 1
            if i >= len(text):
                raise EngineeringError('Unterminated quoted string')
            stack[-1].append(''.join(chars))
            i += 1
        else:
            j = i
            while i < len(text) and not text[i].isspace() and text[i] not in '();':
                i += 1
            stack[-1].append(Atom(text[j:i]))
    roots = [x for x in stack[0] if not isinstance(x, Comment)]
    if len(stack) != 1 or len(roots) != 1 or not isinstance(roots[0], list):
        raise EngineeringError('Expected one balanced S-expression root')
    return roots[0]


def dumps(value: Any, depth: int = 0) -> str:
    if isinstance(value, Comment):
        return str(value) + '\n' + '  ' * depth
    if isinstance(value, Atom):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        parts = []
        for i, child in enumerate(value):
            sep = ('\n' + '  ' * (depth + 1)) if i and isinstance(child, (list, Comment)) else (' ' if i else '')
            parts.append(sep + dumps(child, depth + 1))
        return '(' + ''.join(parts) + ')'
    raise TypeError(type(value).__name__)


def children(tree: list, tag: str) -> list[list]:
    return [x for x in tree if isinstance(x, list) and x and x[0] == tag]


def child(tree: list, tag: str, default: Any = None) -> Any:
    return next(iter(children(tree, tag)), default)


def value(tree: list, tag: str, default: Any = None) -> Any:
    c = child(tree, tag)
    return c[1] if c is not None and len(c) > 1 else default


def set_child(tree: list, tag: str, *values: Any) -> list:
    c = child(tree, tag)
    if c is None:
        c = node(tag, *values)
        tree.append(c)
    else:
        c[1:] = values
    return c


def walk(tree: list) -> Iterator[list]:
    yield tree
    for x in tree:
        if isinstance(x, list):
            yield from walk(x)


def load(path: str | Path) -> list:
    return parse(Path(path).read_text())
