from __future__ import annotations

import ast
import operator
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

_ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

_ALLOWED_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_FUNCS = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": lambda val, digits=2: val.quantize(Decimal(10) ** -int(digits), rounding=ROUND_HALF_UP),
}


class UnsafeFormulaError(ValueError):
    pass


def evaluate_decimal_formula(formula: str, variables: dict[str, Decimal], precision: int = 4) -> Decimal:
    """Safely evaluate restricted arithmetic expressions over Decimal inputs (no eval/exec)."""
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError as exc:
        raise UnsafeFormulaError(f"Invalid formula syntax: {formula}") from exc

    def _eval_node(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return Decimal(str(node.value))
            raise UnsafeFormulaError("Only numeric constants are permitted")
        if isinstance(node, ast.Name):
            if node.id not in variables:
                raise KeyError(f"Missing variable '{node.id}' for calculation")
            return variables[node.id]
        if isinstance(node, ast.BinOp):
            op_fn = _ALLOWED_BINOPS.get(type(node.op))
            if not op_fn:
                raise UnsafeFormulaError(f"Disallowed binary operator: {type(node.op).__name__}")
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            if isinstance(node.op, ast.Div) and right == Decimal("0"):
                raise ZeroDivisionError("Division by zero in deterministic calculation")
            return op_fn(left, right)
        if isinstance(node, ast.UnaryOp):
            op_fn = _ALLOWED_UNARYOPS.get(type(node.op))
            if not op_fn:
                raise UnsafeFormulaError(f"Disallowed unary operator: {type(node.op).__name__}")
            return op_fn(_eval_node(node.operand))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
                raise UnsafeFormulaError("Disallowed function call in formula")
            args = [_eval_node(arg) for arg in node.args]
            return _ALLOWED_FUNCS[node.func.id](*args)
        raise UnsafeFormulaError(f"Disallowed AST node: {type(node).__name__}")

    result = _eval_node(tree)
    if not isinstance(result, Decimal):
        result = Decimal(str(result))
    quant = Decimal(10) ** -precision
    return result.quantize(quant, rounding=ROUND_HALF_UP).normalize()
