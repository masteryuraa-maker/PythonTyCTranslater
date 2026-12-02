import ast
from dataclasses import dataclass


@dataclass
class TranspileResult:
    code: str
    success: bool
    error_line: int | None = None


class TranspileError(Exception):
    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line


class CppTranspiler(ast.NodeVisitor):
    TYPE_MAP = {
        "int": "int",
        "float": "double",
        "str": "std::string",
        "bool": "bool",
        "None": "void",
    }

    BUILTIN_FUNCS = {
        "print", "input", "len", "range", "abs", "min", "max",
        "int", "float", "str", "bool", "round", "pow"
    }

    def __init__(self):
        self._reset()

    def _reset(self):
        self.scopes = {"global": {}}
        self.current_scope = "global"
        self.current_class = None
        self.classes = {}  # class_name -> {"fields": dict, "methods": set}
        self.known_functions = set(self.BUILTIN_FUNCS)
        self.includes = set()
        self.classes_code = []
        self.functions_code = []
        self.main_code = []
        self.indent_level = 1

    def _validate_python_code(self, source_code: str) -> ast.Module:
        """
        Pre-compilation check using Python's native bytecode compiler.
        Catches syntax errors, invalid indentation, break/continue outside loops,
        return outside functions, duplicate arguments, etc.
        """
        compile(source_code, "<PyConvert>", "exec")
        return ast.parse(source_code)

    def transpile(self, source_code: str) -> TranspileResult:
        self._reset()

        if not source_code or not source_code.strip():
            return TranspileResult(
                code="// Enter Python code on the left and click Translate ->",
                success=True,
            )

        try:
            tree = self._validate_python_code(source_code)
        except SyntaxError as e:
            pointer = " " * max((e.offset or 1) - 1, 0) + "^"
            err_line = e.text.rstrip("\n") if e.text else ""
            msg = (
                f"// Error (SyntaxError) at line {e.lineno}: {e.msg}\n"
                f"//   {err_line}\n"
                f"//   {pointer}"
            )
            return TranspileResult(code=msg, success=False, error_line=e.lineno)
        except Exception as e:
            return TranspileResult(
                code=f"// Error ({type(e).__name__}): {e}",
                success=False,
            )

        try:
            # Pre-register top-level classes and functions so forward calls work
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    self.known_functions.add(node.name)
                elif isinstance(node, ast.ClassDef):
                    self.classes[node.name] = {"fields": {}, "methods": set()}
                    self.known_functions.add(node.name)

            self.visit(tree)
        except TranspileError as e:
            line_info = f" at line {e.line}" if e.line else ""
            return TranspileResult(
                code=f"// Error (TranspileError){line_info}: {e}",
                success=False,
                error_line=e.line,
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

        if self.classes_code:
            lines.extend(self.classes_code)
            lines.append("")

        if self.functions_code:
            lines.extend(self.functions_code)
            lines.append("")

        lines.append("int main() {")
        lines.extend(self.main_code)
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines)

    def _indent(self) -> str:
        return "    " * self.indent_level

    def _emit(self, code: str):
        line = f"{self._indent()}{code}"
        if self.current_class is not None:
            self.classes_code.append(line)
        elif self.current_scope == "global":
            self.main_code.append(line)
        else:
            self.functions_code.append(line)

    def _lookup_var(self, name: str) -> str | None:
        if name in self.scopes[self.current_scope]:
            return self.scopes[self.current_scope][name]
        if name in self.scopes["global"]:
            return self.scopes["global"][name]
        return None

    def _map_annotation(self, annotation: ast.AST | None) -> str | None:
        if annotation is None:
            return None
        if isinstance(annotation, ast.Name) and annotation.id in self.TYPE_MAP:
            cpp_t = self.TYPE_MAP[annotation.id]
            if cpp_t == "std::string":
                self.includes.add("<string>")
            return cpp_t
        if isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name):
            if annotation.value.id == "list":
                self.includes.add("<vector>")
                inner = self._map_annotation(annotation.slice) or "int"
                return f"std::vector<{inner}>"
        if isinstance(annotation, ast.Constant) and annotation.value is None:
            return "void"
        return None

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
        elif isinstance(node, ast.JoinedStr):
            self.includes.add("<string>")
            return "std::string"
        elif isinstance(node, ast.Name):
            return self._lookup_var(node.id) or "auto"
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
        elif isinstance(node, ast.List):
            self.includes.add("<vector>")
            if node.elts:
                return f"std::vector<{self._infer_type(node.elts[0])}>"
            return "std::vector<int>"
        elif isinstance(node, ast.ListComp):
            self.includes.add("<vector>")
            return f"std::vector<{self._infer_type(node.elt)}>"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id
            if fname in self.classes:
                return fname
            if fname == "int" or fname == "len" or fname == "round":
                return "int"
            if fname == "float":
                return "double"
            if fname == "str" or fname == "input":
                self.includes.add("<string>")
                return "std::string"
            if fname == "bool":
                return "bool"
        return "auto"

    def _has_return_value(self, body: list[ast.stmt]) -> bool:
        for stmt in body:
            for child in ast.walk(stmt):
                if isinstance(child, ast.Return) and child.value is not None:
                    return True
        return False

    # --- Root Module ---
    def visit_Module(self, node: ast.Module):
        for stmt in node.body:
            self.visit(stmt)

    def visit_Pass(self, node: ast.Pass):
        self._emit("// pass")

    # --- Stage 1: Literals, names, f-strings, lists, attributes ---
    def visit_Constant(self, node: ast.Constant) -> str:
        if isinstance(node.value, bool):
            return "true" if node.value else "false"
        if isinstance(node.value, str):
            self.includes.add("<string>")
            escaped = node.value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            return f'"{escaped}"'
        if node.value is None:
            return "nullptr"
        return str(node.value)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> str:
        """Handles Python f-strings: f'Hello {name}, age {age}'."""
        self.includes.add("<string>")
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                escaped = str(value.value).replace("\\", "\\\\").replace('"', '\\"')
                parts.append(f'std::string("{escaped}")')
            elif isinstance(value, ast.FormattedValue):
                expr_code = self.visit(value.value)
                expr_type = self._infer_type(value.value)
                if expr_type == "std::string":
                    parts.append(expr_code)
                else:
                    parts.append(f"std::to_string({expr_code})")
        return " + ".join(parts) if parts else 'std::string("")'

    def visit_Name(self, node: ast.Name) -> str:
        if node.id == "self" and self.current_class is not None:
            return "(*this)"
        if (
            self._lookup_var(node.id) is None
            and node.id not in self.known_functions
            and node.id not in self.classes
        ):
            raise TranspileError(
                f"NameError: identifier '{node.id}' is not defined.",
                line=node.lineno,
            )
        return node.id

    def visit_Attribute(self, node: ast.Attribute) -> str:
        if isinstance(node.value, ast.Name) and node.value.id == "self" and self.current_class:
            return f"this->{node.attr}"
        obj_code = self.visit(node.value)
        return f"{obj_code}.{node.attr}"

    def visit_List(self, node: ast.List) -> str:
        self.includes.add("<vector>")
        elems = ", ".join(self.visit(el) for el in node.elts)
        return f"{{{elems}}}"

    def visit_Subscript(self, node: ast.Subscript) -> str:
        return f"{self.visit(node.value)}[{self.visit(node.slice)}]"

    def visit_ListComp(self, node: ast.ListComp) -> str:
        """Converts simple list comprehensions [expr for x in range(n)] into C++ IIFE lambdas."""
        if len(node.generators) != 1:
            raise TranspileError("Nested list comprehensions are not supported yet.", line=node.lineno)
        gen = node.generators[0]
        if not isinstance(gen.target, ast.Name):
            raise TranspileError("List comprehension target must be a single variable.", line=node.lineno)

        self.includes.add("<vector>")
        var_name = gen.target.id
        prev_type = self.scopes[self.current_scope].get(var_name)
        self.scopes[self.current_scope][var_name] = "int"

        elem_type = self._infer_type(node.elt)
        elt_code = self.visit(node.elt)

        if (
            isinstance(gen.iter, ast.Call)
            and isinstance(gen.iter.func, ast.Name)
            and gen.iter.func.id == "range"
        ):
            r_args = [self.visit(a) for a in gen.iter.args]
            start = r_args[0] if len(r_args) >= 2 else "0"
            stop = r_args[1] if len(r_args) >= 2 else r_args[0]
            step = r_args[2] if len(r_args) == 3 else "1"
            loop_hdr = f"for (int {var_name} = {start}; {var_name} < {stop}; {var_name} += {step})"
        else:
            iter_code = self.visit(gen.iter)
            loop_hdr = f"for (auto {var_name} : {iter_code})"

        cond_code = ""
        if gen.ifs:
            conds = " && ".join(self.visit(c) for c in gen.ifs)
            cond_code = f"if ({conds}) "

        if prev_type is None:
            del self.scopes[self.current_scope][var_name]
        else:
            self.scopes[self.current_scope][var_name] = prev_type

        return (
            f"[&]() {{ std::vector<{elem_type}> _res; "
            f"{loop_hdr} {{ {cond_code}_res.push_back({elt_code}); }} "
            f"return _res; }}()"
        )

    # --- Stage 2: Math, Logic, Ternary ---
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
            raise TranspileError(f"Unsupported binary operator: {type(node.op).__name__}", line=node.lineno)
        return f"({left} {op_str} {right})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        operand = self.visit(node.operand)
        if isinstance(node.op, ast.USub):
            return f"-{operand}"
        if isinstance(node.op, ast.UAdd):
            return f"+{operand}"
        if isinstance(node.op, ast.Not):
            return f"!({operand})"
        raise TranspileError(f"Unsupported unary operator: {type(node.op).__name__}", line=node.lineno)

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
                raise TranspileError(f"Unsupported comparison operator: {type(op).__name__}", line=node.lineno)
            parts.append(f"{left} {op_str} {right}")
            left = right
        return " && ".join(parts)

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op_str = " && " if isinstance(node.op, ast.And) else " || "
        values = [f"({self.visit(v)})" for v in node.values]
        return op_str.join(values)

    def visit_IfExp(self, node: ast.IfExp) -> str:
        """Ternary operator: a if cond else b -> (cond ? a : b)."""
        return f"({self.visit(node.test)} ? {self.visit(node.body)} : {self.visit(node.orelse)})"

    # --- Stage 3: Variables & Attributes ---
    def visit_Assign(self, node: ast.Assign):
        if len(node.targets) != 1:
            raise TranspileError("Multiple assignment (a = b = 1) is not supported yet.", line=node.lineno)

        target = node.targets[0]
        val_code = self.visit(node.value)

        if isinstance(target, ast.Name):
            var_name = target.id
            scope = self.scopes[self.current_scope]
            if var_name not in scope:
                cpp_type = self._infer_type(node.value)
                scope[var_name] = cpp_type
                self._emit(f"{cpp_type} {var_name} = {val_code};")
            else:
                self._emit(f"{var_name} = {val_code};")
        elif isinstance(target, ast.Attribute):
            if isinstance(target.value, ast.Name) and target.value.id == "self" and self.current_class:
                field_type = self._infer_type(node.value)
                fields = self.classes[self.current_class]["fields"]
                if target.attr not in fields:
                    fields[target.attr] = field_type
                self._emit(f"this->{target.attr} = {val_code};")
            else:
                self._emit(f"{self.visit(target)} = {val_code};")
        elif isinstance(target, ast.Subscript):
            self._emit(f"{self.visit(target)} = {val_code};")
        else:
            raise TranspileError("Unsupported assignment target.", line=node.lineno)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        cpp_type = self._map_annotation(node.annotation) or "auto"
        if isinstance(node.target, ast.Name):
            var_name = node.target.id
            self.scopes[self.current_scope][var_name] = cpp_type
            if node.value is not None:
                self._emit(f"{cpp_type} {var_name} = {self.visit(node.value)};")
            else:
                self._emit(f"{cpp_type} {var_name};")
        elif (
            isinstance(node.target, ast.Attribute)
            and isinstance(node.target.value, ast.Name)
            and node.target.value.id == "self"
            and self.current_class
        ):
            self.classes[self.current_class]["fields"][node.target.attr] = cpp_type
            if node.value is not None:
                self._emit(f"this->{node.target.attr} = {self.visit(node.value)};")

    def visit_AugAssign(self, node: ast.AugAssign):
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
            raise TranspileError(f"Unsupported augmented operator: {type(node.op).__name__}", line=node.lineno)

        if isinstance(node.target, ast.Name):
            if self._lookup_var(node.target.id) is None:
                raise TranspileError(
                    f"NameError: variable '{node.target.id}' is not defined before '{op_str}'.",
                    line=node.lineno,
                )
            self._emit(f"{node.target.id} {op_str} {val_code};")
        elif isinstance(node.target, ast.Attribute):
            self._emit(f"{self.visit(node.target)} {op_str} {val_code};")
        elif isinstance(node.target, ast.Subscript):
            self._emit(f"{self.visit(node.target)} {op_str} {val_code};")

    # --- Stage 4: Calls & Builtins ---
    def visit_Expr(self, node: ast.Expr):
        # Ignore standalone docstrings
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return
        res = self.visit(node.value)
        if res:
            self._emit(f"{res};")

    def visit_Call(self, node: ast.Call) -> str:
        # Built-in functions
        if isinstance(node.func, ast.Name):
            fname = node.func.id

            if fname == "print":
                self.includes.add("<iostream>")
                if not node.args:
                    return "std::cout << std::endl"
                args_str = ' << " " << '.join(self.visit(arg) for arg in node.args)
                return f"std::cout << {args_str} << std::endl"

            if fname == "input":
                self.includes.add("<iostream>")
                self.includes.add("<string>")
                if node.args:
                    prompt = self.visit(node.args[0])
                    return f'[&]() {{ std::cout << {prompt}; std::string _s; std::getline(std::cin, _s); return _s; }}()'
                return '[&]() { std::string _s; std::getline(std::cin, _s); return _s; }()'

            if fname == "len" and len(node.args) == 1:
                return f"static_cast<int>({self.visit(node.args[0])}.size())"

            if fname == "abs" and len(node.args) == 1:
                self.includes.add("<cmath>")
                return f"std::abs({self.visit(node.args[0])})"

            if fname in ("min", "max") and len(node.args) == 2:
                self.includes.add("<algorithm>")
                return f"std::{fname}({self.visit(node.args[0])}, {self.visit(node.args[1])})"

            if fname == "int" and len(node.args) == 1:
                arg_t = self._infer_type(node.args[0])
                arg_c = self.visit(node.args[0])
                return f"std::stoi({arg_c})" if arg_t == "std::string" else f"static_cast<int>({arg_c})"

            if fname == "float" and len(node.args) == 1:
                arg_t = self._infer_type(node.args[0])
                arg_c = self.visit(node.args[0])
                return f"std::stod({arg_c})" if arg_t == "std::string" else f"static_cast<double>({arg_c})"

            if fname == "str" and len(node.args) == 1:
                self.includes.add("<string>")
                return f"std::to_string({self.visit(node.args[0])})"

            if fname == "bool" and len(node.args) == 1:
                return f"static_cast<bool>({self.visit(node.args[0])})"

            # Class instantiation or user-defined function call
            if fname not in self.known_functions and fname not in self.classes:
                raise TranspileError(
                    f"NameError: function or class '{fname}' is not defined.",
                    line=node.lineno,
                )

            args_str = ", ".join(self.visit(arg) for arg in node.args)
            return f"{fname}({args_str})"

        # Method calls: list.append(), obj.method()
        if isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr == "append" and len(node.args) == 1:
                return f"{self.visit(node.func.value)}.push_back({self.visit(node.args[0])})"
            if attr == "pop" and len(node.args) == 0:
                return f"{self.visit(node.func.value)}.pop_back()"

            obj_code = self.visit(node.func.value)
            args_str = ", ".join(self.visit(arg) for arg in node.args)
            if obj_code == "(*this)":
                return f"this->{attr}({args_str})"
            return f"{obj_code}.{attr}({args_str})"

        raise TranspileError("Unsupported callable expression.", line=node.lineno)

    # --- Stage 5: Conditionals ---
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

    # --- Stage 6: Loops ---
    def visit_While(self, node: ast.While):
        self._emit(f"while ({self.visit(node.test)}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self._emit("}")

    def visit_For(self, node: ast.For):
        if not isinstance(node.target, ast.Name):
            raise TranspileError("Only a single iterator variable is supported in for loops.", line=node.lineno)

        var_name = node.target.id

        if (
            isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id == "range"
        ):
            args = [self.visit(a) for a in node.iter.args]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            elif len(args) == 3:
                start, stop, step = args[0], args[1], args[2]
            else:
                raise TranspileError("range() accepts 1 to 3 arguments.", line=node.lineno)

            cmp_op = ">" if step.startswith("-") else "<"
            inc_expr = f"{var_name}++" if step == "1" else f"{var_name} += {step}"

            self.scopes[self.current_scope][var_name] = "int"
            self._emit(f"for (int {var_name} = {start}; {var_name} {cmp_op} {stop}; {inc_expr}) {{")
            self.indent_level += 1
            for stmt in node.body:
                self.visit(stmt)
            self.indent_level -= 1
            self._emit("}")
            return

        iter_target = self.visit(node.iter)
        self.scopes[self.current_scope][var_name] = "auto"
        self._emit(f"for (auto {var_name} : {iter_target}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self._emit("}")

    def visit_Break(self, node: ast.Break):
        self._emit("break;")

    def visit_Continue(self, node: ast.Continue):
        self._emit("continue;")

    # --- Stage 7: Exceptions (try / except) ---
    def visit_Try(self, node: ast.Try):
        self._emit("try {")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1

        if node.handlers:
            self._emit("} catch (...) {")
            self.indent_level += 1
            for stmt in node.handlers[0].body:
                self.visit(stmt)
            self.indent_level -= 1
        self._emit("}")

    # --- Stage 8: Functions & Methods ---
    def visit_FunctionDef(self, node: ast.FunctionDef):
        func_name = node.name
        is_method = self.current_class is not None
        scope_key = f"{self.current_class}.{func_name}" if is_method else func_name

        prev_scope = self.current_scope
        prev_indent = self.indent_level

        self.current_scope = scope_key
        self.scopes[scope_key] = {}

        if not is_method:
            self.known_functions.add(func_name)
            self.indent_level = 0
        else:
            self.classes[self.current_class]["methods"].add(func_name)
            self.indent_level = 1

        args_list = node.args.args
        if is_method:
            if not args_list or args_list[0].arg != "self":
                raise TranspileError(
                    f"Method '{func_name}' must take 'self' as its first parameter.",
                    line=node.lineno,
                )
            args_list = args_list[1:]

        defaults = [None] * (len(args_list) - len(node.args.defaults)) + list(node.args.defaults)
        template_types = []
        params_cpp = []

        for idx, (arg, default_val) in enumerate(zip(args_list, defaults)):
            param_name = arg.arg
            mapped_type = self._map_annotation(arg.annotation)
            if mapped_type:
                param_type = mapped_type
            elif default_val is not None:
                param_type = self._infer_type(default_val)
            else:
                t_name = f"T{idx + 1}"
                template_types.append(f"typename {t_name}")
                param_type = t_name

            self.scopes[scope_key][param_name] = param_type
            if default_val is not None:
                params_cpp.append(f"{param_type} {param_name} = {self.visit(default_val)}")
            else:
                params_cpp.append(f"{param_type} {param_name}")

        if template_types:
            self._emit(f"template <{', '.join(template_types)}>")

        # Constructor __init__ -> ClassName(...)
        if is_method and func_name == "__init__":
            self._emit(f"{self.current_class}({', '.join(params_cpp)}) {{")
        else:
            ret_type = self._map_annotation(node.returns)
            if ret_type is None:
                ret_type = "auto" if self._has_return_value(node.body) else "void"
            self._emit(f"{ret_type} {func_name}({', '.join(params_cpp)}) {{")

        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1

        self._emit("}")
        if not is_method:
            self.functions_code.append("")

        self.current_scope = prev_scope
        self.indent_level = prev_indent

    def visit_Return(self, node: ast.Return):
        if node.value is None:
            self._emit("return;")
        else:
            self._emit(f"return {self.visit(node.value)};")

    # --- Stage 9: OOP Classes ---
    def visit_ClassDef(self, node: ast.ClassDef):
        class_name = node.name
        prev_class = self.current_class
        self.current_class = class_name

        if class_name not in self.classes:
            self.classes[class_name] = {"fields": {}, "methods": set()}

        base_clause = ""
        if node.bases:
            bases = [self.visit(b) for b in node.bases if isinstance(b, ast.Name)]
            if bases:
                base_clause = " : " + ", ".join(f"public {b}" for b in bases)

        start_idx = len(self.classes_code)
        self.classes_code.append(f"class {class_name}{base_clause} {{")
        self.classes_code.append("public:")

        self.indent_level = 1
        for stmt in node.body:
            if isinstance(stmt, ast.FunctionDef):
                self.visit(stmt)
            elif isinstance(stmt, ast.Pass):
                continue
            elif isinstance(stmt, ast.Assign):
                # Class-level attributes
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        f_type = self._infer_type(stmt.value)
                        self._emit(f"{f_type} {target.id} = {self.visit(stmt.value)};")
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
                continue
            else:
                raise TranspileError(
                    f"Construct '{type(stmt).__name__}' inside class '{class_name}' is not supported.",
                    line=getattr(stmt, "lineno", node.lineno),
                )

        # Inject discovered instance fields (self.x) right after 'public:'
        fields = self.classes[class_name]["fields"]
        if fields:
            field_lines = [f"    {f_type} {f_name};" for f_name, f_type in fields.items()]
            self.classes_code[start_idx + 2:start_idx + 2] = field_lines + [""]

        self.classes_code.append("};")
        self.classes_code.append("")

        self.current_class = prev_class
        self.indent_level = 1

    def generic_visit(self, node: ast.AST):
        raise TranspileError(
            f"Construct '{type(node).__name__}' is not supported yet.",
            line=getattr(node, "lineno", None),
        )