"""Garde-fous statiques, sans dépendance externe."""
import ast
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
MODULES = ("analyse", "factions", "conversions", "puissance", "objectifs",
           "boosters", "evaluation", "notation", "sequences", "plans",
           "report", "actions", "bga")
DOMAIN = {"analyse", "factions", "conversions", "puissance", "objectifs", "boosters"}
UPPER = {"evaluation", "notation", "sequences", "plans", "report"}
BASE = sys.argv[1] if len(sys.argv) > 1 else None

def imports(tree):
    result = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            result.add(node.module.split(".")[0])
    return result & set(MODULES)

def functions(tree):
    result = {}
    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.path = []
        def visit_FunctionDef(self, node):
            self.path.append(node.name)
            key = ".".join(self.path)
            result[key] = max(result.get(key, 0), node.end_lineno - node.lineno + 1)
            self.generic_visit(node)
            self.path.pop()
        visit_AsyncFunctionDef = visit_FunctionDef
        visit_ClassDef = visit_FunctionDef
    Visitor().visit(tree)
    return result

def previous(module):
    return ast.parse(subprocess.check_output(
        ["git", "show", f"{BASE}:{module}.py"], cwd=ROOT, text=True))

def main():
    errors = []
    for module in MODULES:
        tree = ast.parse((ROOT / f"{module}.py").read_text(encoding="utf-8"))
        deps = imports(tree)
        forbidden = UPPER if module in DOMAIN else (
            {"notation", "sequences", "plans", "report"} if module == "evaluation" else set())
        old = previous(module) if BASE else None
        old_deps = imports(old) if old else set()
        # Existing exceptions are not expanded. With no base, show all violations.
        for dep in sorted((deps & forbidden) - old_deps):
            errors.append(f"{module}: forbidden dependency {dep}")
        if old:
            for dep in sorted(deps - old_deps):
                errors.append(f"{module}: new internal dependency {dep}; architecture review required")
            old_sizes = functions(old)
            for name, size in functions(tree).items():
                before = old_sizes.get(name, 0)
                # Legacy large functions are frozen against further growth.
                if size > max(120, before):
                    errors.append(f"{module}.{name}: {before} -> {size} lines; extract a helper")
        print(module, "dependencies:", ", ".join(sorted(deps)))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Architecture: OK")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
