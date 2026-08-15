import datetime
import re
from typing import Any, Dict

class VariableContext:
    """Stores variables and evaluates {{expression}} templates safely."""
    def __init__(self, initial_vars: Dict[str, Any] = None):
        self._vars: Dict[str, Any] = initial_vars or {}
        # Built-in helper functions
        self._funcs = {
            "today": lambda: datetime.date.today().isoformat(),
            "now": lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "upper": lambda s: str(s).upper(),
            "lower": lambda s: str(s).lower(),
            "len": lambda v: len(v) if hasattr(v, "__len__") else 0,
            "str": str,
            "int": int,
            "float": float,
        }

    def set(self, key: str, val: Any):
        self._vars[key] = val

    def get(self, key: str, default: Any = None) -> Any:
        return self._vars.get(key, default)

    def all_vars(self) -> Dict[str, Any]:
        return dict(self._vars)

    def eval_expr(self, expr_str: str) -> Any:
        """Evaluates a pythonic expression using safe eval globals."""
        expr_str = expr_str.strip()
        if not expr_str:
            return ""
        
        # Build safe evaluation context
        eval_globals = {"__builtins__": {}}
        eval_globals.update(self._funcs)
        eval_globals.update(self._vars)
        
        try:
            return eval(expr_str, eval_globals)
        except Exception:
            # Fallback to variable lookup or raw string
            return self._vars.get(expr_str, expr_str)

    def render_template(self, text: str) -> str:
        """Replaces all {{expression}} tags in text with evaluated values."""
        if not isinstance(text, str) or "{{" not in text:
            return text

        def _replacer(match):
            raw_expr = match.group(1).strip()
            val = self.eval_expr(raw_expr)
            return str(val) if val is not None else ""

        pattern = r"\{\{\s*(.*?)\s*\}\}"
        return re.sub(pattern, _replacer, text)
