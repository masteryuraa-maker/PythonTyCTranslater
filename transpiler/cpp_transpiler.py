import ast
from dataclasses import dataclass
from typing import Any, Optional, List, Dict, Set, Tuple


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
        "list": "std::vector",
        "dict": "std::map",
        "set": "std::set",
        "tuple": "std::tuple",
    }

    BUILTIN_FUNCS = {
        "print", "input", "len", "range", "abs", "min", "max",
        "int", "float", "str", "bool", "round", "pow",
        "enumerate", "zip", "sorted", "reversed", "sum", "any", "all",
        "isinstance", "type"
    }

    def __init__(self):
        self._reset()

    def _reset(self):
        # Scopes store variable name -> type string
        self.scopes: Dict[str, Dict[str, str]] = {"global": {}}
        self.current_scope = "global"
        self.current_class: Optional[str] = None
        
        # Class metadata
        self.classes: Dict[str, Dict[str, Any]] = {} 
        
        self.known_functions: Set[str] = set(self.BUILTIN_FUNCS)
        self.includes: Set[str] = set()
        
        # Code storage
        self.classes_code: List[str] = []
        self.functions_code: List[str] = []
        self.main_code: List[str] = []
        
        self.indent_level = 1
        
        # For tracking temporary variables in complex expressions
        self.temp_var_counter = 0

    def _validate_python_code(self, source_code: str) -> ast.Module:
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
            # Pre-register top-level classes and functions
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    self.known_functions.add(node.name)
                elif isinstance(node, ast.ClassDef):
                    self.classes[node.name] = {"fields": {}, "methods": set(), "bases": []}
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
            import traceback
            tb = traceback.format_exc()
            return TranspileResult(
                code=f"// Internal Error ({type(e).__name__}): {e}\n{tb}",
                success=False,
            )

        return TranspileResult(code=self._assemble_code(), success=True)

    def _get_temp_name(self) -> str:
        self.temp_var_counter += 1
        return f"_tmp_{self.temp_var_counter}"

    def _assemble_code(self) -> str:
        lines = []
        # Standard includes
        standard_includes = ["<iostream>", "<string>", "<vector>", "<algorithm>", "<cmath>", "<map>", "<set>", "<tuple>"]
        for inc in sorted(self.includes):
            lines.append(f"#include {inc}")
        
        # Add any missing standard headers based on usage? 
        # The visitor adds them dynamically. If none added but main exists, maybe add iostream/string just in case?
        # Better to rely on dynamic addition.
        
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

    def _lookup_var(self, name: str) -> Optional[str]:
        if name in self.scopes[self.current_scope]:
            return self.scopes[self.current_scope][name]
        if name in self.scopes["global"]:
            return self.scopes["global"][name]
        return None

    def _map_annotation(self, annotation: ast.AST | None) -> Optional[str]:
        if annotation is None:
            return None
        if isinstance(annotation, ast.Name):
            if annotation.id in self.TYPE_MAP:
                cpp_t = self.TYPE_MAP[annotation.id]
                if cpp_t.startswith("std::"):
                    header_map = {
                        "std::string": "<string>",
                        "std::vector": "<vector>",
                        "std::map": "<map>",
                        "std::set": "<set>",
                        "std::tuple": "<tuple>"
                    }
                    h = header_map.get(cpp_t.split("<")[0])
                    if h: self.includes.add(h)
                return cpp_t
            # Check if it's a user-defined class
            if annotation.id in self.classes:
                return annotation.id
            return None
            
        if isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name):
            base_type_id = annotation.value.id
            if base_type_id in self.TYPE_MAP:
                cpp_base = self.TYPE_MAP[base_type_id]
                inner_types = []
                
                # Handle single index or tuple index
                slice_node = annotation.slice
                if isinstance(slice_node, ast.Index): # Python 3.8+ usually removes Index, but safe check
                    slice_node = slice_node.value
                
                if isinstance(slice_node, ast.Tuple):
                    for elt in slice_node.elts:
                        t = self._map_annotation(elt)
                        inner_types.append(t if t else "auto")
                else:
                    t = self._map_annotation(slice_node)
                    inner_types.append(t if t else "auto")
                
                if cpp_base == "std::vector":
                    self.includes.add("<vector>")
                    return f"std::vector<{', '.join(inner_types)}>"
                elif cpp_base == "std::map":
                    self.includes.add("<map>")
                    if len(inner_types) >= 2:
                        return f"std::map<{inner_types[0]}, {inner_types[1]}>"
                    return "std::map<int, int>" # fallback
                elif cpp_base == "std::set":
                    self.includes.add("<set>")
                    return f"std::set<{inner_types[0]}>" if inner_types else "std::set<int>"
                elif cpp_base == "std::tuple":
                    self.includes.add("<tuple>")
                    return f"std::tuple<{', '.join(inner_types)}>"
                    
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
            if node.value is None:
                return "nullptr"
        elif isinstance(node, ast.JoinedStr):
            self.includes.add("<string>")
            return "std::string"
        elif isinstance(node, ast.Name):
            t = self._lookup_var(node.id)
            if t: return t
            if node.id in self.classes: return node.id
            return "auto"
        elif isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Div):
                return "double"
            left_t = self._infer_type(node.left)
            right_t = self._infer_type(node.right)
            if "double" in (left_t, right_t): return "double"
            if "std::string" in (left_t, right_t): return "std::string"
            if left_t == "int" and right_t == "int": return "int"
            return "auto"
        elif isinstance(node, (ast.Compare, ast.BoolOp)):
            return "bool"
        elif isinstance(node, ast.List):
            self.includes.add("<vector>")
            if node.elts:
                elem_t = self._infer_type(node.elts[0])
                return f"std::vector<{elem_t}>"
            return "std::vector<int>"
        elif isinstance(node, ast.Dict):
            self.includes.add("<map>")
            if node.keys:
                k_t = self._infer_type(node.keys[0])
                v_t = self._infer_type(node.values[0])
                return f"std::map<{k_t}, {v_t}>"
            return "std::map<int, int>"
        elif isinstance(node, ast.Set):
            self.includes.add("<set>")
            if node.elts:
                elem_t = self._infer_type(node.elts[0])
                return f"std::set<{elem_t}>"
            return "std::set<int>"
        elif isinstance(node, ast.Tuple):
            self.includes.add("<tuple>")
            types = [self._infer_type(e) for e in node.elts]
            return f"std::tuple<{', '.join(types)}>"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id
            if fname in self.classes:
                return fname
            if fname in ("int", "len", "round", "id", "hash"):
                return "int"
            if fname in ("float", "sum"): # sum returns same type usually, simplified
                return "double" if fname == "float" else "auto"
            if fname in ("str", "input", "repr"):
                self.includes.add("<string>")
                return "std::string"
            if fname == "bool":
                return "bool"
            if fname == "list":
                self.includes.add("<vector>")
                return "std::vector<int>" # default guess
            if fname == "dict":
                self.includes.add("<map>")
                return "std::map<int, int>"
            if fname == "set":
                self.includes.add("<set>")
                return "std::set<int>"
            if fname == "tuple":
                self.includes.add("<tuple>")
                return "std::tuple<int>"
            if fname == "enumerate":
                 # Returns iterator of pairs
                 self.includes.add("<utility>")
                 return "auto" 
            if fname == "zip":
                 self.includes.add("<utility>")
                 return "auto"
        elif isinstance(node, ast.Attribute):
             # Method call result inference is hard without full analysis, return auto
             return "auto"
             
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

    # --- Literals ---
    def visit_Constant(self, node: ast.Constant) -> str:
        if isinstance(node.value, bool):
            return "true" if node.value else "false"
        if isinstance(node.value, str):
            self.includes.add("<string>")
            escaped = node.value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
            return f'"{escaped}"'
        if node.value is None:
            return "nullptr"
        if isinstance(node.value, bytes):
            # Simple bytes to string literal conversion might be needed, skipping for now or treating as string
            self.includes.add("<string>")
            return f'"{node.value.decode(errors="ignore")}"'
        return str(node.value)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> str:
        self.includes.add("<string>")
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                if isinstance(value.value, str):
                     escaped = value.value.replace("\\", "\\\\").replace('"', '\\"')
                     parts.append(f'std::string("{escaped}")')
                else:
                     parts.append(f"std::to_string({value.value})")
            elif isinstance(value, ast.FormattedValue):
                expr_code = self.visit(value.value)
                expr_type = self._infer_type(value.value)
                if expr_type == "std::string":
                    parts.append(expr_code)
                elif expr_type in ("int", "double", "bool"):
                    parts.append(f"std::to_string({expr_code})")
                else:
                    # Fallback for unknown types, assume streamable or convert to string via helper if existed
                    parts.append(f"[&]() {{ std::ostringstream oss; oss << {expr_code}; return oss.str(); }}()")
                    self.includes.add("<sstream>")
        return " + ".join(parts) if parts else 'std::string("")'

    def visit_Name(self, node: ast.Name) -> str:
        if node.id == "self" and self.current_class is not None:
            return "(*this)"
        
        # Check if it's a defined variable
        if self._lookup_var(node.id) is not None:
            return node.id
            
        # Check if it's a function or class
        if node.id in self.known_functions or node.id in self.classes:
            return node.id
            
        # Special builtins that are names
        if node.id in ("True", "False", "None"):
             return self.visit_Constant(ast.Constant(value={"True": True, "False": False, "None": None}[node.id]))

        raise TranspileError(
            f"NameError: identifier '{node.id}' is not defined.",
            line=node.lineno,
        )

    def visit_Attribute(self, node: ast.Attribute) -> str:
        obj_code = self.visit(node.value)
        
        # Special handling for common string/list methods if accessed directly? 
        # Usually handled in Call. Here we just return the accessor.
        if isinstance(node.value, ast.Name) and node.value.id == "self" and self.current_class:
            return f"this->{node.attr}"
            
        return f"{obj_code}.{node.attr}"

    def visit_List(self, node: ast.List) -> str:
        self.includes.add("<vector>")
        elems = ", ".join(self.visit(el) for el in node.elts)
        return f"{{{elems}}}"

    def visit_Dict(self, node: ast.Dict) -> str:
        self.includes.add("<map>")
        items = []
        for k, v in zip(node.keys, node.values):
            if k is None: # Unpacking **kwargs, not supported simply
                continue
            k_code = self.visit(k)
            v_code = self.visit(v)
            items.append(f"{{{k_code}, {v_code}}}")
        return "{" + ", ".join(items) + "}"

    def visit_Set(self, node: ast.Set) -> str:
        self.includes.add("<set>")
        elems = ", ".join(self.visit(el) for el in node.elts)
        return f"{{{elems}}}"

    def visit_Tuple(self, node: ast.Tuple) -> str:
        self.includes.add("<tuple>")
        elems = ", ".join(self.visit(el) for el in node.elts)
        return f"std::make_tuple({elems})"

    def visit_Subscript(self, node: ast.Subscript) -> str:
        val_code = self.visit(node.value)
        slice_code = self.visit(node.slice)
        
        # Handle dict access: d[key] -> d.at(key) or d[key]
        # In C++, map supports [], vector supports [].
        # If it's a negative index, simple translation fails. Assuming positive for now.
        return f"{val_code}[{slice_code}]"

    def visit_Slice(self, node: ast.Slice) -> str:
        # Slices like [1:2] are hard in C++ without helper functions.
        # Returning a placeholder or raising error is safer.
        raise TranspileError("Slicing syntax (start:stop:step) is not fully supported in this simple transpiler.", line=node.lineno)

    def visit_Index(self, node: ast.Index) -> str:
        # Python 3.8+ deprecated Index, but old ASTs have it
        return self.visit(node.value)

    def visit_ExtSlice(self, node: ast.ExtSlice) -> str:
        raise TranspileError("Extended slices are not supported.", line=node.lineno)

    # --- Expressions ---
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
            # Floor division in C++ for ints is just /, for doubles need floor()
            if self._infer_type(node.left) == "double" or self._infer_type(node.right) == "double":
                self.includes.add("<cmath>")
                return f"std::floor(({left} / {right}))"
            return f"({left} / {right})"

        if isinstance(node.op, ast.Mod):
            # % works for ints. For strings/doubles it's different.
            if self._infer_type(node.left) == "std::string":
                 raise TranspileError("String formatting with % is not supported. Use f-strings or .format().", line=node.lineno)
            return f"({left} % {right})"

        ops = {
            ast.Add: "+", ast.Sub: "-", ast.Mult: "*", 
            ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^",
            ast.LShift: "<<", ast.RShift: ">>"
        }
        op_str = ops.get(type(node.op))
        if not op_str:
            raise TranspileError(f"Unsupported binary operator: {type(node.op).__name__}", line=node.lineno)
        return f"({left} {op_str} {right})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        operand = self.visit(node.operand)
        if isinstance(node.op, ast.USub):
            return f"-({operand})"
        if isinstance(node.op, ast.UAdd):
            return f"+({operand})"
        if isinstance(node.op, ast.Not):
            return f"!({operand})"
        if isinstance(node.op, ast.Invert):
            return f"~({operand})"
        raise TranspileError(f"Unsupported unary operator: {type(node.op).__name__}", line=node.lineno)

    def visit_Compare(self, node: ast.Compare) -> str:
        ops = {
            ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
            ast.Gt: ">", ast.GtE: ">=", ast.Is: "==", ast.IsNot: "!=",
            ast.In: "IN", ast.NotIn: "NOT_IN"
        }
        
        left = self.visit(node.left)
        parts = []
        
        for op, comparator in zip(node.ops, node.comparators):
            right = self.visit(comparator)
            op_type = type(op)
            
            if op_type in (ast.In, ast.NotIn):
                # Check if right is a container
                r_type = self._infer_type(comparator)
                if "vector" in r_type or "set" in r_type or "map" in r_type:
                    # std::find or count
                    self.includes.add("<algorithm>")
                    if op_type == ast.In:
                         # Simplified: assumes vector/set/map find
                         # For map, checking key existence is different. 
                         # Let's use a generic lambda approach or specific checks.
                         # For simplicity, let's assume vector/set for now using std::find
                         temp_res = self._get_temp_name()
                         self._emit(f"bool {temp_res}_found = false;") # This won't work inside expression easily
                         # Better: use a helper macro or inline logic if possible.
                         # Inline for vector: std::find(vec.begin(), vec.end(), x) != vec.end()
                         if "vector" in r_type:
                             expr = f"(std::find({right}.begin(), {right}.end(), {left}) != {right}.end())"
                         elif "set" in r_type:
                             expr = f"({right}.count({left}) > 0)"
                         elif "map" in r_type:
                             expr = f"({right}.count({left}) > 0)" # Checks key
                         else:
                             raise TranspileError("'in' operator only supported for vector, set, map.", line=node.lineno)
                         
                         if op_type == ast.NotIn:
                             expr = f"!{expr}"
                         parts.append(expr)
                    else:
                         raise TranspileError("Complex 'not in' logic needs more context.", line=node.lineno)
                else:
                    raise TranspileError("'in' operator requires iterable on right side.", line=node.lineno)
            else:
                op_str = ops.get(op_type)
                if not op_str:
                    raise TranspileError(f"Unsupported comparison operator: {op_type.__name__}", line=node.lineno)
                parts.append(f"{left} {op_str} {right}")
                left = right # Chain comparisons: a < b < c becomes (a < b) && (b < c)
                
        return " && ".join(parts)

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op_str = " && " if isinstance(node.op, ast.And) else " || "
        values = [f"({self.visit(v)})" for v in node.values]
        return op_str.join(values)

    def visit_IfExp(self, node: ast.IfExp) -> str:
        return f"({self.visit(node.test)} ? {self.visit(node.body)} : {self.visit(node.orelse)})"

    # --- Statements ---
    def visit_Assign(self, node: ast.Assign):
        if len(node.targets) != 1:
            raise TranspileError("Multiple assignment (a = b = 1) is not supported yet.", line=node.lineno)

        target = node.targets[0]
        val_code = self.visit(node.value)
        val_type = self._infer_type(node.value)

        if isinstance(target, ast.Name):
            var_name = target.id
            scope = self.scopes[self.current_scope]
            
            # Global declaration
            if "global" in [d.arg for d in getattr(node, 'names', [])]: # Not standard ast way, usually separate statement
                 pass 

            if var_name not in scope:
                # Determine type
                cpp_type = val_type
                if cpp_type == "auto":
                    cpp_type = "auto" # Let compiler deduce
                
                scope[var_name] = cpp_type
                self._emit(f"{cpp_type} {var_name} = {val_code};")
            else:
                # Reassignment
                existing_type = scope[var_name]
                # If types mismatch significantly, might need cast, but auto handles most
                self._emit(f"{var_name} = {val_code};")
                
        elif isinstance(target, ast.Attribute):
            if isinstance(target.value, ast.Name) and target.value.id == "self" and self.current_class:
                field_type = val_type
                fields = self.classes[self.current_class]["fields"]
                if target.attr not in fields:
                    fields[target.attr] = field_type
                self._emit(f"this->{target.attr} = {val_code};")
            else:
                self._emit(f"{self.visit(target)} = {val_code};")
                
        elif isinstance(target, ast.Subscript):
            self._emit(f"{self.visit(target)} = {val_code};")
            
        elif isinstance(target, ast.Tuple):
            # Tuple unpacking: a, b = ...
            # Requires RHS to be a tuple or compatible structure
            rhs_type = self._infer_type(node.value)
            if "tuple" not in rhs_type:
                 raise TranspileError("Tuple unpacking requires RHS to be a tuple.", line=node.lineno)
            
            # Create temp variable for RHS
            temp_name = self._get_temp_name()
            self._emit(f"auto {temp_name} = {val_code};")
            
            for i, elt in enumerate(target.elts):
                if isinstance(elt, ast.Name):
                    var_name = elt.id
                    # Get element type from tuple definition if possible, else auto
                    elem_type = "auto" 
                    if var_name not in self.scopes[self.current_scope]:
                        self.scopes[self.current_scope][var_name] = elem_type
                        self._emit(f"{elem_type} {var_name} = std::get<{i}>({temp_name});")
                    else:
                        self._emit(f"{var_name} = std::get<{i}>({temp_name});")
                else:
                    raise TranspileError("Only simple variable names supported in tuple unpacking targets.", line=node.lineno)
        else:
            raise TranspileError("Unsupported assignment target.", line=node.lineno)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        cpp_type = self._map_annotation(node.annotation)
        if not cpp_type:
            cpp_type = self._infer_type(node.value) if node.value else "auto"
            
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
            ast.Add: "+=", ast.Sub: "-=", ast.Mult: "*=", ast.Div: "/=", 
            ast.Mod: "%=", ast.BitAnd: "&=", ast.BitOr: "|=", ast.BitXor: "^=",
            ast.LShift: "<<=", ast.RShift: ">>="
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

    def visit_Global(self, node: ast.Global):
        # In C++, globals are accessible everywhere. We just ensure they are registered in global scope if defined later.
        # For now, we don't generate special code, but we could warn.
        pass

    def visit_Nonlocal(self, node: ast.Nonlocal):
        # C++ doesn't have nonlocal. Lambdas capture by reference [&].
        pass

    def visit_Expr(self, node: ast.Expr):
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return # Docstring
        res = self.visit(node.value)
        if res:
            self._emit(f"{res};")

    def visit_Call(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            fname = node.func.id

            if fname == "print":
                self.includes.add("<iostream>")
                if not node.args:
                    return "std::cout << std::endl"
                
                args_strs = []
                for arg in node.args:
                    args_strs.append(self.visit(arg))
                
                # Handle sep and end keywords if present
                sep = " "
                end = "std::endl"
                for kw in node.keywords:
                    if kw.arg == "sep":
                        sep_val = self.visit(kw.value)
                        # Assume sep is a string literal
                        sep = sep_val.strip('"') 
                    elif kw.arg == "end":
                        end = self.visit(kw.value)
                
                # Build cout chain
                out_parts = []
                for i, s in enumerate(args_strs):
                    out_parts.append(s)
                    if i < len(args_strs) - 1:
                        out_parts.append(f'"{sep}"')
                
                final_expr = " << ".join(out_parts)
                return f"std::cout << {final_expr} << {end}"

            if fname == "input":
                self.includes.add("<iostream>")
                self.includes.add("<string>")
                if node.args:
                    prompt = self.visit(node.args[0])
                    return f'[&]() {{ std::cout << {prompt}; std::string _s; std::getline(std::cin, _s); return _s; }}()'
                return '[&]() { std::string _s; std::getline(std::cin, _s); return _s; }()'

            if fname == "len" and len(node.args) == 1:
                arg_code = self.visit(node.args[0])
                # String length vs container size
                arg_type = self._infer_type(node.args[0])
                if arg_type == "std::string":
                    return f"static_cast<int>({arg_code}.length())"
                return f"static_cast<int>({arg_code}.size())"

            if fname == "abs" and len(node.args) == 1:
                self.includes.add("<cmath>")
                return f"std::abs({self.visit(node.args[0])})"

            if fname in ("min", "max"):
                self.includes.add("<algorithm>")
                if len(node.args) == 1 and isinstance(node.args[0], (ast.List, ast.Tuple)):
                    # min([1,2,3]) -> needs initializer_list or loop
                    # Simplified: only support 2 args or iterables if we can expand
                    raise TranspileError("min/max with single iterable argument not fully supported. Use 2 args or manual loop.", line=node.lineno)
                elif len(node.args) >= 2:
                    args = [self.visit(a) for a in node.args]
                    current = args[0]
                    for a in args[1:]:
                        current = f"std::{fname}({current}, {a})"
                    return current
                else:
                    raise TranspileError("min/max requires at least 2 arguments in this transpiler version.", line=node.lineno)

            if fname == "int" and len(node.args) == 1:
                arg_t = self._infer_type(node.args[0])
                arg_c = self.visit(node.args[0])
                if arg_t == "std::string":
                    self.includes.add("<string>")
                    return f"std::stoi({arg_c})"
                return f"static_cast<int>({arg_c})"

            if fname == "float" and len(node.args) == 1:
                arg_t = self._infer_type(node.args[0])
                arg_c = self.visit(node.args[0])
                if arg_t == "std::string":
                    self.includes.add("<string>")
                    return f"std::stod({arg_c})"
                return f"static_cast<double>({arg_c})"

            if fname == "str" and len(node.args) == 1:
                self.includes.add("<string>")
                arg_t = self._infer_type(node.args[0])
                arg_c = self.visit(node.args[0])
                if arg_t == "std::string":
                    return arg_c
                return f"std::to_string({arg_c})"

            if fname == "bool" and len(node.args) == 1:
                return f"static_cast<bool>({self.visit(node.args[0])})"

            if fname == "enumerate":
                # Hard to return directly. Usually used in for loops.
                # If called standalone, it's tricky. We'll assume it's used in For loop context mostly.
                # For general call, we can't easily represent an iterator object without structs.
                raise TranspileError("enumerate() should be used within a for-loop context in this transpiler.", line=node.lineno)

            if fname == "zip":
                raise TranspileError("zip() should be used within a for-loop context in this transpiler.", line=node.lineno)

            if fname == "sorted":
                self.includes.add("<algorithm>")
                self.includes.add("<vector>")
                arg_c = self.visit(node.args[0])
                # Copy to vector then sort
                temp_vec = self._get_temp_name()
                # This modifies state... better to return an expression that does it?
                # C++ doesn't have easy inline sorting returning new collection.
                # We will emit a block? No, visit_Call must return string.
                # Strategy: Return a lambda that sorts a copy.
                return f"[&]() {{ auto _v = {arg_c}; std::sort(_v.begin(), _v.end()); return _v; }}()"

            if fname == "reversed":
                self.includes.add("<algorithm>")
                arg_c = self.visit(node.args[0])
                return f"[&]() {{ auto _v = {arg_c}; std::reverse(_v.begin(), _v.end()); return _v; }}()"

            if fname == "sum":
                self.includes.add("<numeric>")
                arg_c = self.visit(node.args[0])
                start = "0"
                if len(node.args) > 1:
                    start = self.visit(node.args[1])
                return f"std::accumulate({arg_c}.begin(), {arg_c}.end(), {start})"

            if fname == "isinstance":
                # Runtime type checking is hard in C++.
                raise TranspileError("isinstance() is not supported in static C++ transpilation.", line=node.lineno)

            # User defined function or class instantiation
            if fname not in self.known_functions and fname not in self.classes:
                raise TranspileError(
                    f"NameError: function or class '{fname}' is not defined.",
                    line=node.lineno,
                )

            args_str = ", ".join(self.visit(arg) for arg in node.args)
            # Keywords for user functions? Ignored for now.
            return f"{fname}({args_str})"

        # Method calls
        if isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            obj_code = self.visit(node.func.value)
            obj_type = self._infer_type(node.func.value)
            
            # String methods
            if obj_type == "std::string":
                if attr == "upper":
                    return f"[&]() {{ std::string s = {obj_code}; std::transform(s.begin(), s.end(), s.begin(), ::toupper); return s; }}()"
                if attr == "lower":
                    return f"[&]() {{ std::string s = {obj_code}; std::transform(s.begin(), s.end(), s.begin(), ::tolower); return s; }}()"
                if attr == "strip":
                    # Simple trim
                    return f"[&]() {{ std::string s = {obj_code}; s.erase(0, s.find_first_not_of(' \\t\\n')); s.erase(s.find_last_not_of(' \\t\\n') + 1); return s; }}()"
                if attr == "split":
                    self.includes.add("<vector>")
                    self.includes.add("<sstream>")
                    sep = " "
                    if node.args:
                        sep = self.visit(node.args[0]).strip('"')
                    return f"[&]() {{ std::vector<std::string> parts; std::stringstream ss({obj_code}); std::string item; while(std::getline(ss, item, '{sep}')) parts.push_back(item); return parts; }}()"
                if attr == "join":
                    self.includes.add("<string>")
                    if not node.args:
                        raise TranspileError("join requires an iterable argument.", line=node.lineno)
                    iterable = self.visit(node.args[0])
                    return f"[&]() {{ std::string res; bool first=true; for(const auto& part : {iterable}) {{ if(!first) res += {obj_code}; res += part; first=false; }} return res; }}()"
                if attr == "find":
                    return f"{obj_code}.find({self.visit(node.args[0])})"
                if attr == "replace":
                    self.includes.add("<string>")
                    if len(node.args) != 2:
                        raise TranspileError("replace expects 2 arguments.", line=node.lineno)
                    old = self.visit(node.args[0])
                    new = self.visit(node.args[1])
                    return f"[&]() {{ std::string s = {obj_code}; size_t pos = 0; while ((pos = s.find({old}, pos)) != std::string::npos) {{ s.replace(pos, {old}.length(), {new}); pos += {new}.length(); }} return s; }}()"

            # List methods
            if "vector" in obj_type:
                if attr == "append":
                    return f"{obj_code}.push_back({self.visit(node.args[0])})"
                if attr == "pop":
                    if node.args:
                        idx = self.visit(node.args[0])
                        return f"[&]() {{ auto val = {obj_code}[{idx}]; {obj_code}.erase({obj_code}.begin() + {idx}); return val; }}()"
                    return f"[&]() {{ auto val = {obj_code}.back(); {obj_code}.pop_back(); return val; }}()"
                if attr == "insert":
                    if len(node.args) == 2:
                        idx = self.visit(node.args[0])
                        val = self.visit(node.args[1])
                        return f"{obj_code}.insert({obj_code}.begin() + {idx}, {val})"
                if attr == "extend":
                    return f"{obj_code}.insert({obj_code}.end(), {self.visit(node.args[0])}.begin(), {self.visit(node.args[0])}.end())"
                if attr == "remove":
                    self.includes.add("<algorithm>")
                    val = self.visit(node.args[0])
                    return f"{obj_code}.erase(std::find({obj_code}.begin(), {obj_code}.end(), {val}))"
                if attr == "index":
                    self.includes.add("<algorithm>")
                    val = self.visit(node.args[0])
                    return f"std::distance({obj_code}.begin(), std::find({obj_code}.begin(), {obj_code}.end(), {val}))"

            # Dict methods
            if "map" in obj_type:
                if attr == "keys":
                    self.includes.add("<vector>")
                    return f"[&]() {{ std::vector<decltype({obj_code}.begin()->first)> ks; for(auto& p : {obj_code}) ks.push_back(p.first); return ks; }}()"
                if attr == "values":
                    self.includes.add("<vector>")
                    return f"[&]() {{ std::vector<decltype({obj_code}.begin()->second)> vs; for(auto& p : {obj_code}) vs.push_back(p.second); return vs; }}()"
                if attr == "items":
                    self.includes.add("<vector>")
                    self.includes.add("<utility>")
                    return f"[&]() {{ std::vector<std::pair<decltype({obj_code}.begin()->first), decltype({obj_code}.begin()->second)>> its; for(auto& p : {obj_code}) its.push_back(p); return its; }}()"
                if attr == "get":
                    if len(node.args) >= 2:
                        key = self.visit(node.args[0])
                        default = self.visit(node.args[1])
                        return f"[&]() {{ auto it = {obj_code}.find({key}); return (it != {obj_code}.end()) ? it->second : {default}; }}()"
                    else:
                        key = self.visit(node.args[0])
                        return f"{obj_code}[{key}]" # Dangerous if not exists

            # Generic method call
            args_str = ", ".join(self.visit(arg) for arg in node.args)
            if obj_code == "(*this)":
                return f"this->{attr}({args_str})"
            return f"{obj_code}.{attr}({args_str})"

        raise TranspileError("Unsupported callable expression.", line=node.lineno)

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
            # Support tuple unpacking in for loop: for k, v in dict.items()
            if isinstance(node.target, ast.Tuple):
                pass # Handled below
            else:
                raise TranspileError("Only single variable or tuple unpacking supported in for loops.", line=node.lineno)

        iter_node = node.iter
        
        # Case 1: range()
        if (
            isinstance(iter_node, ast.Call)
            and isinstance(iter_node.func, ast.Name)
            and iter_node.func.id == "range"
        ):
            args = [self.visit(a) for a in iter_node.args]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            elif len(args) == 3:
                start, stop, step = args[0], args[1], args[2]
            else:
                raise TranspileError("range() accepts 1 to 3 arguments.", line=node.lineno)

            cmp_op = ">" if step.startswith("-") else "<"
            inc_expr = f"{node.target.id}++" if step == "1" else f"{node.target.id} += {step}"

            if isinstance(node.target, ast.Name):
                self.scopes[self.current_scope][node.target.id] = "int"
                self._emit(f"for (int {node.target.id} = {start}; {node.target.id} {cmp_op} {stop}; {inc_expr}) {{")
            else:
                raise TranspileError("Range loop target must be a name.", line=node.lineno)

            self.indent_level += 1
            for stmt in node.body:
                self.visit(stmt)
            self.indent_level -= 1
            self._emit("}")
            return

        # Case 2: enumerate()
        if (
            isinstance(iter_node, ast.Call)
            and isinstance(iter_node.func, ast.Name)
            and iter_node.func.id == "enumerate"
            and len(iter_node.args) == 1
        ):
            if not isinstance(node.target, ast.Tuple) or len(node.target.elts) != 2:
                raise TranspileError("enumerate() requires 'for i, val in ...'", line=node.lineno)
            
            idx_name = node.target.elts[0].id
            val_name = node.target.elts[1].id
            iterable = self.visit(iter_node.args[0])
            iter_type = self._infer_type(iter_node.args[0])
            
            self.scopes[self.current_scope][idx_name] = "int"
            self.scopes[self.current_scope][val_name] = "auto"
            
            # Manual counter approach for simplicity across containers
            self._emit(f"int {idx_name} = 0;")
            self._emit(f"for (const auto& {val_name} : {iterable}) {{")
            self.indent_level += 1
            for stmt in node.body:
                self.visit(stmt)
            self._emit(f"{idx_name}++;")
            self.indent_level -= 1
            self._emit("}")
            return

        # Case 3: zip()
        if (
            isinstance(iter_node, ast.Call)
            and isinstance(iter_node.func, ast.Name)
            and iter_node.func.id == "zip"
        ):
            if not isinstance(node.target, ast.Tuple):
                raise TranspileError("zip() requires multiple variables in target.", line=node.lineno)
            
            n_vars = len(node.target.elts)
            if len(iter_node.args) != n_vars:
                raise TranspileError("Number of variables in zip target must match number of iterables.", line=node.lineno)
            
            # This is complex to do inline. We'll create iterators manually.
            # Simplification: Only supports 2 iterables for now.
            if n_vars != 2:
                raise TranspileError("Only zip with 2 iterables supported currently.", line=node.lineno)
                
            it1 = self.visit(iter_node.args[0])
            it2 = self.visit(iter_node.args[1])
            v1 = node.target.elts[0].id
            v2 = node.target.elts[1].id
            
            self.scopes[self.current_scope][v1] = "auto"
            self.scopes[self.current_scope][v2] = "auto"
            
            self._emit(f"auto it1_end = {it1}.end();")
            self._emit(f"auto it2 = {it2}.begin();")
            self._emit(f"for (auto it1 = {it1}.begin(); it1 != it1_end && it2 != {it2}.end(); ++it1, ++it2) {{")
            self.indent_level += 1
            self._emit(f"const auto& {v1} = *it1;")
            self._emit(f"const auto& {v2} = *it2;")
            for stmt in node.body:
                self.visit(stmt)
            self.indent_level -= 1
            self._emit("}")
            return

        # Case 4: General iteration
        iter_target = self.visit(iter_node)
        
        if isinstance(node.target, ast.Name):
            var_name = node.target.id
            self.scopes[self.current_scope][var_name] = "auto"
            self._emit(f"for (auto {var_name} : {iter_target}) {{")
        elif isinstance(node.target, ast.Tuple):
            # Iterating over dict items or list of tuples
            # E.g., for k, v in my_dict.items()
            # Or for a, b in my_list_of_tuples
            # We iterate over the container, then unpack into tuple vars
            # Need temp var for the element
            elem_temp = self._get_temp_name()
            self._emit(f"for (const auto& {elem_temp} : {iter_target}) {{")
            self.indent_level += 1
            for i, elt in enumerate(node.target.elts):
                if isinstance(elt, ast.Name):
                    var_name = elt.id
                    self.scopes[self.current_scope][var_name] = "auto"
                    # If it's a pair (from map), use .first/.second. If tuple, use get<i>.
                    # Heuristic: if iter_type is map, assume pair.
                    iter_type = self._infer_type(iter_node)
                    if "map" in iter_type:
                        if i == 0: self._emit(f"const auto& {var_name} = {elem_temp}.first;")
                        else: self._emit(f"const auto& {var_name} = {elem_temp}.second;")
                    else:
                        self._emit(f"const auto& {var_name} = std::get<{i}>({elem_temp});")
                else:
                    raise TranspileError("Only names supported in tuple unpacking loop targets.", line=node.lineno)
            self.indent_level -= 1
            self._emit("}")
            return # Already emitted closing brace
        else:
            raise TranspileError("Unsupported for loop target.", line=node.lineno)

        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self._emit("}")

    def visit_Break(self, node: ast.Break):
        self._emit("break;")

    def visit_Continue(self, node: ast.Continue):
        self._emit("continue;")

    # --- Exceptions ---
    def visit_Try(self, node: ast.Try):
        self._emit("try {")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1

        if node.handlers:
            # Simplified: catch all exceptions
            self._emit("} catch (...) {")
            self.indent_level += 1
            # Execute first handler body
            for stmt in node.handlers[0].body:
                self.visit(stmt)
            self.indent_level -= 1
        self._emit("}")

    def visit_Raise(self, node: ast.Raise):
        self.includes.add("<stdexcept>")
        if node.exc:
            exc_code = self.visit(node.exc)
            # If it's a string, throw runtime_error
            if self._infer_type(node.exc) == "std::string":
                self._emit(f"throw std::runtime_error({exc_code});")
            else:
                self._emit(f"throw {exc_code};")
        else:
            self._emit("throw;")

    def visit_Assert(self, node: ast.Assert):
        self.includes.add("<cassert>")
        test = self.visit(node.test)
        if node.msg:
            msg = self.visit(node.msg)
            self._emit(f"assert({test} && \"Assertion failed: \" + {msg});")
        else:
            self._emit(f"assert({test});")

    # --- Functions & Classes ---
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

    def visit_ClassDef(self, node: ast.ClassDef):
        class_name = node.name
        prev_class = self.current_class
        self.current_class = class_name

        if class_name not in self.classes:
            self.classes[class_name] = {"fields": {}, "methods": set(), "bases": []}
        
        # Store bases for inheritance
        if node.bases:
            for b in node.bases:
                if isinstance(b, ast.Name):
                    self.classes[class_name]["bases"].append(b.id)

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

# Test cases
def run_tests():
    transpiler = CppTranspiler()
    
    tests = [
        {
            "name": "Basic Variables & Print",
            "code": """
x = 10
y = 3.5
s = "Hello"
print(x, y, s)
"""
        },
        {
            "name": "Loops & Lists",
            "code": """
nums = [1, 2, 3]
for i in nums:
    print(i)
    
for j in range(5):
    print(j)
"""
        },
        {
            "name": "Functions",
            "code": """
def add(a, b):
    return a + b

result = add(2, 3)
print(result)
"""
        },
        {
            "name": "Dicts",
            "code": """
d = {"a": 1, "b": 2}
print(d["a"])
for k, v in d.items():
    print(k, v)
"""
        },
        {
            "name": "Classes",
            "code": """
class Dog:
    def __init__(self, name):
        self.name = name
    def bark(self):
        print(self.name + " says woof")

my_dog = Dog("Rex")
my_dog.bark()
"""
        },
        {
            "name": "String Methods",
            "code": """
s = "  Hello World  "
print(s.strip())
print(s.upper())
parts = s.split(" ")
print(len(parts))
"""
        }
    ]

    for test in tests:
        print(f"--- Testing: {test['name']} ---")
        result = transpiler.transpile(test["code"])
        if result.success:
            print("SUCCESS")
            print(result.code)
        else:
            print("FAILED")
            print(result.code)
        print("\n")

if __name__ == "__main__":
    run_tests()