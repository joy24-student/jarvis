import subprocess
import os
from pathlib import Path

def auto_commit_and_push(repo_dir: str | Path | None = None, commit_message: str = "Auto-update from JARVIS AI Studio Task") -> tuple[bool, str]:
    if not repo_dir:
        repo_dir = Path(__file__).resolve().parent.parent

    repo_path = Path(repo_dir)
    if not (repo_path / ".git").exists():
        return False, f"Directory '{repo_path}' is not a valid Git repository."

    try:
        st = subprocess.run(["git", "status", "--porcelain"], cwd=repo_path, capture_output=True, text=True)
        if not st.stdout.strip():
            return True, "No changes to commit."

        subprocess.run(["git", "add", "."], cwd=repo_path, check=True)

        subprocess.run(["git", "commit", "-m", commit_message], cwd=repo_path, check=True)

        push_res = subprocess.run(["git", "push"], cwd=repo_path, capture_output=True, text=True)
        if push_res.returncode == 0:
            print(f"[Git Auto-Commit] Changes committed and pushed: '{commit_message}'")
            return True, f"Committed and pushed successfully: '{commit_message}'"
        else:
            print(f"[Git Auto-Commit] Committed locally, push output: {push_res.stderr}")
            return True, f"Committed locally. Push result: {push_res.stderr.strip()}"

    except Exception as e:
        print(f"[Git Auto-Commit] Error: {e}")
        return False, f"Git Commit Failed: {e}"
