from __future__ import annotations

import ast
from dataclasses import dataclass


class PolicyViolation(ValueError):
    """Raised when an expression requests a capability outside the policy."""


ALLOWED_CALLS = {
    "abs",
    "all",
    "any",
    "dict",
    "len",
    "list",
    "max",
    "min",
    "range",
    "round",
    "set",
    "sorted",
    "sum",
    "tuple",
}

ALLOWED_NODE_TYPES = (
    ast.Expression,
    ast.Constant,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Set,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.Name,
    ast.Load,
    ast.Call,
    ast.Subscript,
    ast.Slice,
    ast.operator,
    ast.unaryop,
    ast.boolop,
    ast.cmpop,
)


@dataclass(frozen=True)
class ValidatedExpression:
    source: str
    node_count: int


def validate_expression(source: str) -> ValidatedExpression:
    cleaned = source.strip()
    if not cleaned:
        raise PolicyViolation("Expression is empty")
    if len(cleaned) > 500:
        raise PolicyViolation("Expression exceeds 500 characters")

    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise PolicyViolation("Only a single Python expression is allowed") from exc

    nodes = list(ast.walk(tree))
    if len(nodes) > 80:
        raise PolicyViolation("Expression exceeds the AST node limit")

    for node in nodes:
        if not isinstance(node, ALLOWED_NODE_TYPES):
            raise PolicyViolation(f"Node type {type(node).__name__} is not allowed")
        if isinstance(node, ast.Attribute):
            raise PolicyViolation("Attribute access is not allowed")
        if isinstance(node, ast.Name) and node.id not in ALLOWED_CALLS:
            raise PolicyViolation(f"Name {node.id!r} is not allowed")
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_CALLS):
            raise PolicyViolation("Only allowlisted builtin calls are allowed")
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and len(node.value) > 1_000:
                raise PolicyViolation("String literal exceeds 1,000 characters")
            if isinstance(node.value, (int, float)) and abs(node.value) > 1_000_000:
                raise PolicyViolation("Numeric literal exceeds the configured magnitude")

    return ValidatedExpression(source=cleaned, node_count=len(nodes))
