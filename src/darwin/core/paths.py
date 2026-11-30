"""Project-relative paths."""

from pathlib import Path


class ProjectPaths:
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise NotADirectoryError(self.root)

    def contained(self, relative: str) -> Path:
        candidate = Path(relative)
        if candidate.is_absolute():
            raise ValueError("path must be relative")
        path = (self.root / candidate).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("path escapes project root")
        return path

    def existing(self, relative: str) -> Path:
        return self.contained(relative).resolve(strict=True)

    def output_directory(self, relative: str) -> Path:
        path = self.contained(relative)
        allowed = (self.root / "artifacts" / "outputs").resolve()
        if not allowed.is_relative_to(self.root) or not path.is_relative_to(allowed):
            raise ValueError("output must be within artifacts/outputs")
        path.mkdir(parents=True, exist_ok=True)
        return path
