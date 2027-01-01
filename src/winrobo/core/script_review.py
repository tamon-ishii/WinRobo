"""Advisory checks for direct calls in editor scripts. This is not a sandbox."""

import ast

_REVIEW_CALLS = {
    "exec", "eval", "__import__", "system", "popen", "Popen", "rmtree",
    "unlink", "remove", "rmdir", "startfile", "urlopen", "connect",
    "subprocess.run", "subprocess.call", "subprocess.check_output",
    "requests.post", "requests.put", "requests.get", "requests.delete",
}


def review_calls(code: str) -> list[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    findings = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute):
            name = func.attr
            if isinstance(func.value, ast.Name) and name not in _REVIEW_CALLS:
                name = f"{func.value.id}.{name}"
        else:
            continue
        if name in _REVIEW_CALLS:
            findings.append((node.lineno, name))
    return [f"{line} 行目  {name}()" for line, name in sorted(findings)]
