import ast
from dataclasses import dataclass


@dataclass
class TranspileResult:
    code: str
    success: bool
    error_line: int | None = None


class TranspileError(Exception):
    pass


class CppTranspiler(ast.NodeVisitor):
    def __init__(self):
        self._reset()

    def _reset(self):
        self.variables = {}
        self.includes = set()
        self.main_code = []
        self.indent_level = 1

    def transpile(self, source_code: str) -> TranspileResult:
        self._reset()

        if not source_code or not source_code.strip():
            return TranspileResult(
                code="// Enter Python code on the left and click Translate ->",
                success=True,
            )

        try:
            tree = ast.parse(source_code)
        except SyntaxError as e:
            pointer = " " * max((e.offset or 1) - 1, 0) + "^"
            err_line = e.text.rstrip("\n") if e.text else ""
            msg = (
                f"// Error (SyntaxError) at line {e.lineno}: {e.msg}\n"
                f"//   {err_line}\n"
                f"//   {pointer}"
            )
            return TranspileResult(code=msg, success=False, error_line=e.lineno)

        try:
            self.visit(tree)
        except TranspileError as e:
            return TranspileResult(
                code=f"// Error (TranspileError): {e}",
                success=False,
            )
        except Exception as e:
            return TranspileResult(
                code=f"// Error ({type(e).__name__}): {e}",
                success=False,
            )

        return TranspileResult(code=self._assemble_code(), success=True)

    def _assemble_code(self) -> str:
        lines = []
        for inc in sorted(self.includes):
            lines.append(f"#include {inc}")
        if self.includes:
            lines.append("")

        lines.append("int main() {")
        lines.extend(self.main_code)
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines)

    def _indent(self) -> str:
        return "    " * self.indent_level

    def _emit(self, code: str):
        self.main_code.append(f"{self._indent()}{code}")

    def _infer_type(self, node: ast.AST) -> str:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return "bool"
            if isinstance(node.value, int):
                return "int"
            if isinstance(node.value, float):
                return "double"
            if isinstance(node.value, str):
                self.includes.add("<string>")
                return "std::string"
        elif isinstance(node, ast.Name):
            return self.variables.get(node.id, "auto")
        elif isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Div):
                return "double"
            left_t = self._infer_type(node.left)
            right_t = self._infer_type(node.right)
            if "double" in (left_t, right_t):
                return "double"
            if "std::string" in (left_t, right_t):
                return "std::string"
            if left_t == "int" and right_t == "int":
                return "int"
            return "auto"
        elif isinstance(node, (ast.Compare, ast.BoolOp)):
            return "bool"
        return "auto"

    # --- Literals and variable names ---
    def visit_Module(self, node: ast.Module):
        for stmt in node.body:
            self.visit(stmt)
    
    def visit_Constant(self, node: ast.Constant) -> str:
        if isinstance(node.value, bool):
            return "true" if node.value else "false"
        if isinstance(node.value, str):
            self.includes.add("<string>")
            escaped = node.value.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'
        if node.value is None:
            return "nullptr"
        return str(node.value)

    def visit_Name(self, node: ast.Name) -> str:
        return node.id

    # --- Math and logic operations ---
    def visit_BinOp(self, node: ast.BinOp) -> str:
        left = self.visit(node.left)
        right = self.visit(node.right)

        if isinstance(node.op, ast.Pow):
            self.includes.add("<cmath>")
            return f"std::pow({left}, {right})"

        if isinstance(node.op, ast.Div):
            left_t = self._infer_type(node.left)
            right_t = self._infer_type(node.right)
            if left_t == "int" and right_t == "int":
                return f"(static_cast<double>({left}) / {right})"
            return f"({left} / {right})"

        if isinstance(node.op, ast.FloorDiv):
            return f"({left} / {right})"

        ops = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Mod: "%"}
        op_str = ops.get(type(node.op))
        if not op_str:
            raise TranspileError(f"Unsupported operator: {type(node.op).__name__}")
        return f"({left} {op_str} {right})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        operand = self.visit(node.operand)
        if isinstance(node.op, ast.USub):
            return f"-{operand}"
        if isinstance(node.op, ast.UAdd):
            return f"+{operand}"
        if isinstance(node.op, ast.Not):
            return f"!({operand})"
        raise TranspileError(f"Unsupported unary operator: {type(node.op).__name__}")

    def visit_Compare(self, node: ast.Compare) -> str:
        ops = {
            ast.Eq: "==",
            ast.NotEq: "!=",
            ast.Lt: "<",
            ast.LtE: "<=",
            ast.Gt: ">",
            ast.GtE: ">=",
            ast.Is: "==",
            ast.IsNot: "!=",
        }
        left = self.visit(node.left)
        parts = []
        for op, comparator in zip(node.ops, node.comparators):
            right = self.visit(comparator)
            op_str = ops.get(type(op))
            if not op_str:
                raise TranspileError(f"Unsupported comparison: {type(op).__name__}")
            parts.append(f"{left} {op_str} {right}")
            left = right
        return " && ".join(parts)

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op_str = " && " if isinstance(node.op, ast.And) else " || "
        values = [f"({self.visit(v)})" for v in node.values]
        return op_str.join(values)

    # --- Variables ---
    def visit_Assign(self, node: ast.Assign):
        if len(node.targets) != 1:
            raise TranspileError("Multiple assignment (a = b = 1) is not supported yet.")

        target = node.targets[0]
        if not isinstance(target, ast.Name):
            raise TranspileError("Only simple variable assignment is supported.")

        var_name = target.id
        val_code = self.visit(node.value)

        if var_name not in self.variables:
            cpp_type = self._infer_type(node.value)
            self.variables[var_name] = cpp_type
            self._emit(f"{cpp_type} {var_name} = {val_code};")
        else:
            self._emit(f"{var_name} = {val_code};")

    def visit_AugAssign(self, node: ast.AugAssign):
        if not isinstance(node.target, ast.Name):
            raise TranspileError("Augmented assignment is only supported for variables.")

        var_name = node.target.id
        val_code = self.visit(node.value)
        ops = {
            ast.Add: "+=",
            ast.Sub: "-=",
            ast.Mult: "*=",
            ast.Div: "/=",
            ast.Mod: "%=",
        }
        op_str = ops.get(type(node.op))
        if not op_str:
            raise TranspileError(f"Unsupported operator: {type(node.op).__name__}")
        self._emit(f"{var_name} {op_str} {val_code};")

    # --- Console output (print) ---
    def visit_Expr(self, node: ast.Expr):
        res = self.visit(node.value)
        if res:
            self._emit(f"{res};")

    def visit_Call(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name) and node.func.id == "print":
            self.includes.add("<iostream>")
            if not node.args:
                return "std::cout << std::endl"
            args_str = ' << " " << '.join(self.visit(arg) for arg in node.args)
            return f"std::cout << {args_str} << std::endl"

        raise TranspileError("Only print() and range() calls are supported in this version.")

    # --- Conditionals ---
    def visit_If(self, node: ast.If):
        cond = self.visit(node.test)
        self._emit(f"if ({cond}) {{")
        self._emit_if_body_and_else(node)

    def _emit_if_body_and_else(self, node: ast.If):
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1

        if node.orelse:
            if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
                elif_node = node.orelse[0]
                self._emit(f"}} else if ({self.visit(elif_node.test)}) {{")
                self._emit_if_body_and_else(elif_node)
            else:
                self._emit("} else {")
                self.indent_level += 1
                for stmt in node.orelse:
                    self.visit(stmt)
                self.indent_level -= 1
                self._emit("}")
        else:
            self._emit("}")

    # --- Loops ---
    def visit_While(self, node: ast.While):
        self._emit(f"while ({self.visit(node.test)}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self._emit("}")

    def visit_For(self, node: ast.For):
        if not isinstance(node.target, ast.Name):
            raise TranspileError("Only a single iterator variable is supported in for loops.")

        if not (
            isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id == "range"
        ):
            raise TranspileError("Only range() is supported in for loops right now.")

        var_name = node.target.id
        args = [self.visit(a) for a in node.iter.args]

        if len(args) == 1:
            start, stop, step = "0", args[0], "1"
        elif len(args) == 2:
            start, stop, step = args[0], args[1], "1"
        elif len(args) == 3:
            start, stop, step = args[0], args[1], args[2]
        else:
            raise TranspileError("range() accepts 1 to 3 arguments.")

        cmp_op = ">" if step.startswith("-") else "<"
        inc_expr = f"{var_name}++" if step == "1" else f"{var_name} += {step}"

        self.variables[var_name] = "int"
        self._emit(f"for (int {var_name} = {start}; {var_name} {cmp_op} {stop}; {inc_expr}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self._emit("}")

    def visit_Break(self, node: ast.Break):
        self._emit("break;")

    def visit_Continue(self, node: ast.Continue):
        self._emit("continue;")

    def generic_visit(self, node: ast.AST):
        raise TranspileError(
            f"Construct '{type(node).__name__}' (line {getattr(node, 'lineno', '?')}) is not supported yet."
        )