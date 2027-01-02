"""Run the local SQL control experiment from the article directory."""
from pathlib import Path
from runpy import run_path

if __name__ == "__main__":
    run_path(str(Path(__file__).parent / "code" / "verify.py"), run_name="__main__")
