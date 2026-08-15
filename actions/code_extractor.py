import os
import re
import py_compile
from pathlib import Path

def extract_and_apply_code(text: str, root_dir: str | Path | None = None) -> tuple[list[str], list[str], str | None]:
    """
    Extracts fenced code blocks from markdown text, identifies target filepaths,
    writes code to files, and checks syntax.
    Returns: (applied_files, created_files, syntax_error_msg)
    """
    if not root_dir:
        root_dir = Path(__file__).resolve().parent.parent
    root_path = Path(root_dir)

    applied_files = []
    created_files = []
    syntax_error = None

    # Regex pattern for fenced code blocks with optional language and file path comments
    # e.g., ```python file="actions/example.py" or # file: actions/example.py
    code_block_pattern = re.compile(
        r'```(?:[a-zA-Z0-9_\-\+]+)?(?:\s+(?:file=|filepath=)?["\']?([^\n"\']+)["\']?)?\n(.*?)```',
        re.DOTALL
    )

    matches = code_block_pattern.findall(text)
    if not matches:
        return [], [], None

    for declared_file, code_content in matches:
        target_path = None
        declared_file = (declared_file or "").strip()

        # If file path declared in code block header
        if declared_file and ("/" in declared_file or "\\" in declared_file or "." in declared_file):
            target_path = root_path / declared_file
        else:
            # Look for file path comments in the first 5 lines of code (e.g. # file: actions/test.py or // file: src/app.js)
            lines = code_content.strip().split("\n")[:5]
            for line in lines:
                m = re.search(r'(?:#|//|/\*|<!--)\s*(?:file|filepath|path):\s*([^\s\*-->]+)', line, re.IGNORECASE)
                if m:
                    rel_path = m.group(1).strip().strip('"').strip("'")
                    target_path = root_path / rel_path
                    break

        if not target_path:
            continue

        try:
            target_path = target_path.resolve()
            # Ensure target path stays within workspace root directory
            if not str(target_path).startswith(str(root_path.resolve())):
                continue

            target_path.parent.mkdir(parents=True, exist_ok=True)
            is_new = not target_path.exists()

            target_path.write_text(code_content, encoding="utf-8")
            
            rel_name = str(target_path.relative_to(root_path))
            if is_new:
                created_files.append(rel_name)
            else:
                applied_files.append(rel_name)

            print(f"[Code Extractor] Applied code to: {rel_name}")

            # Verify Python syntax if it's a python file
            if target_path.suffix == ".py":
                try:
                    py_compile.compile(str(target_path), doraise=True)
                except py_compile.PyCompileError as err:
                    syntax_error = f"Syntax error in {rel_name}: {err.msg}"
                    print(f"[Code Extractor] Syntax Error Detected: {syntax_error}")

        except Exception as e:
            print(f"[Code Extractor] Error applying file {target_path}: {e}")

    return applied_files, created_files, syntax_error

def build_self_correction_prompt(syntax_error: str, original_code: str) -> str:
    """
    Constructs an autonomous self-correction prompt for AI Studio when syntax errors occur.
    """
    prompt = (
        f"AUTONOMOUS ERROR NOTICE: The previous code snippet produced a compiler/syntax error when applied to the project:\n\n"
        f"ERROR LOG:\n{syntax_error}\n\n"
        f"Please analyze the syntax error above, correct the bug, and re-output the full, fixed code block "
        f"with the target file path declared in the header (e.g. ```python file=\"filepath.py\")."
    )
    return prompt
