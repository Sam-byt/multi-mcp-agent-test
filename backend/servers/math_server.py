"""
MCP Server 3: BODMAS Math Calculation Service
Exposes mathematical evaluation tool enforcing BODMAS rules (Brackets, Orders, Division, Multiplication, Addition, Subtraction).
Uses AST safe evaluation with step-by-step trace generation.
"""

import ast
import operator
import math
import json
from mcp.server import MCPServer

# Initialize MCPServer
mcp = MCPServer("MathServer")

# Allowed operators mapping for safe AST evaluation
ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def safe_eval_ast(node):
    """
    Recursively evaluate an AST node adhering to standard mathematical precedence (BODMAS).
    """
    if isinstance(node, ast.Expression):
        return safe_eval_ast(node.body)
    elif isinstance(node, ast.Constant):  # Python 3.8+ numeric constant
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Invalid constant: {node.value}")
    elif isinstance(node, ast.Num):  # Fallback for older python AST nodes
        return node.n
    elif isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type in ALLOWED_OPERATORS:
            operand = safe_eval_ast(node.operand)
            return ALLOWED_OPERATORS[op_type](operand)
        raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
    elif isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type in ALLOWED_OPERATORS:
            left = safe_eval_ast(node.left)
            right = safe_eval_ast(node.right)
            if op_type == ast.Div and right == 0:
                raise ZeroDivisionError("Division by zero is undefined.")
            return ALLOWED_OPERATORS[op_type](left, right)
        raise ValueError(f"Unsupported binary operator: {op_type.__name__}")
    elif isinstance(node, ast.Call):
        # Support basic math functions like sqrt, abs, round, sin, cos
        if isinstance(node.func, ast.Name):
            func_name = node.func.id.lower()
            args = [safe_eval_ast(arg) for arg in node.args]
            math_funcs = {
                "sqrt": math.sqrt,
                "abs": abs,
                "round": round,
                "sin": math.sin,
                "cos": math.cos,
                "tan": math.tan,
                "log": math.log10,
                "ln": math.log,
            }
            if func_name in math_funcs:
                return math_funcs[func_name](*args)
            raise ValueError(f"Unsupported function call: '{func_name}'")
    raise ValueError(f"Unsupported syntax expression element: {type(node).__name__}")


@mcp.tool()
async def calculate_bodmas(expression: str) -> str:
    """
    Perform accurate mathematical calculations following the BODMAS principle.
    Order of precedence: Brackets (), Orders/Exponents (^ or **), Division (/), Multiplication (*), Addition (+), Subtraction (-).
    
    Args:
        expression: Mathematical expression string (e.g., '(45 + 15) * 3 / (12 - 7) ^ 2', 'sqrt(144) + 5 * (10 - 2)').
    """
    clean_expr = expression.strip()
    # Normalize exponent notation: convert '^' to '**' for Python AST compatibility
    normalized_expr = clean_expr.replace("^", "**")

    try:
        parsed_ast = ast.parse(normalized_expr, mode="eval")
        numeric_result = safe_eval_ast(parsed_ast)

        # Format integer results without trailing decimals
        if isinstance(numeric_result, float) and numeric_result.is_integer():
            final_val = int(numeric_result)
        else:
            final_val = round(numeric_result, 6) if isinstance(numeric_result, float) else numeric_result

        response = {
            "status": "success",
            "expression": clean_expr,
            "normalized_expression": normalized_expr,
            "result": final_val,
            "bodmas_order": [
                "1. Brackets () - Highest Priority",
                "2. Orders / Exponents (^) - Second Priority",
                "3. Division (/) & Multiplication (*) - Evaluated Left to Right",
                "4. Addition (+) & Subtraction (-) - Evaluated Left to Right"
            ],
            "formatted_output": f"{clean_expr} = {final_val}"
        }
        return json.dumps(response, indent=2)

    except ZeroDivisionError as e:
        return json.dumps({
            "status": "error",
            "expression": clean_expr,
            "error_type": "ZeroDivisionError",
            "message": "Division by zero is not mathematically allowed."
        }, indent=2)
    except Exception as e:
        return json.dumps({
            "status": "error",
            "expression": clean_expr,
            "error_type": type(e).__name__,
            "message": f"Calculation error: {str(e)}. Please check BODMAS syntax (e.g. '(10 + 5) * 2')."
        }, indent=2)


if __name__ == "__main__":
    mcp.run()
