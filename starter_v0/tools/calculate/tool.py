from __future__ import annotations

import ast
import operator
from statistics import mean, median
from typing import Any


_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        return float(_OPERATORS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return float(_OPERATORS[type(node.op)](_eval_node(node.operand)))
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def _safe_eval(expression: str) -> float:
    tree = ast.parse(expression, mode="eval")
    return _eval_node(tree)


def calculate(
    expression: str = "",
    numbers: list[float] | None = None,
    operation: str = "expression",
) -> dict[str, Any]:
    numbers = numbers or []
    try:
        if operation == "expression":
            if not expression.strip():
                raise ValueError("expression is required for operation=expression")
            result = _safe_eval(expression)
        elif operation == "sum":
            result = float(sum(numbers))
        elif operation == "average":
            result = float(mean(numbers))
        elif operation == "median":
            result = float(median(numbers))
        elif operation == "min":
            result = float(min(numbers))
        elif operation == "max":
            result = float(max(numbers))
        elif operation == "percent_change":
            if len(numbers) < 2:
                raise ValueError("percent_change requires at least two numbers: [old, new]")
            old, new = numbers[0], numbers[1]
            if old == 0:
                raise ValueError("percent_change cannot use 0 as the old value")
            result = float((new - old) / old * 100)
        else:
            raise ValueError(f"Unsupported operation: {operation}")
        return {
            "tool": "calculate",
            "operation": operation,
            "expression": expression,
            "numbers": numbers,
            "result": result,
        }
    except Exception as exc:
        return {"tool": "calculate", "error": type(exc).__name__, "message": str(exc)}
