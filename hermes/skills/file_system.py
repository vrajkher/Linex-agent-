"""
SKILL: FILE_SYSTEM — read, write, edit, delete, search, monitor files and dirs.
"""

import hashlib
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Iterator, Optional

logger = logging.getLogger("hermes.skills.fs")


class FileSystemSkill:

    # ------------------------------------------------------------------ read
    def read(self, path: str, encoding: str = "utf-8") -> str:
        p = Path(path).expanduser().resolve()
        logger.debug("Reading %s", p)
        return p.read_text(encoding=encoding)

    def read_lines(self, path: str, start: int = 1, end: Optional[int] = None) -> list[str]:
        lines = self.read(path).splitlines()
        return lines[start - 1 : end]

    # ------------------------------------------------------------------ write
    def write(self, path: str, content: str, encoding: str = "utf-8") -> None:
        p = Path(path).expanduser().resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding=encoding)
        logger.info("Wrote %d bytes to %s", len(content), p)

    def append(self, path: str, content: str, encoding: str = "utf-8") -> None:
        p = Path(path).expanduser().resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding=encoding) as f:
            f.write(content)

    # ------------------------------------------------------------------ edit
    def replace(self, path: str, old: str, new: str, count: int = -1) -> int:
        """Replace occurrences of `old` with `new`. Returns number of replacements."""
        content = self.read(path)
        updated, n = (content.replace(old, new), content.count(old)) if count == -1 \
            else (content.replace(old, new, count), min(content.count(old), count))
        self.write(path, updated)
        return n

    def replace_regex(self, path: str, pattern: str, replacement: str, flags: int = 0) -> int:
        content = self.read(path)
        updated, n = re.subn(pattern, replacement, content, flags=flags)
        self.write(path, updated)
        return n

    # ------------------------------------------------------------------ delete
    def delete(self, path: str, confirm: bool = False) -> None:
        p = Path(path).expanduser().resolve()
        if not confirm:
            raise PermissionError("File deletion requires confirm=True")
        if p.is_dir():
            shutil.rmtree(p)
            logger.warning("Deleted directory tree: %s", p)
        else:
            p.unlink()
            logger.info("Deleted file: %s", p)

    # ------------------------------------------------------------------ search
    def find(self, root: str, pattern: str, max_depth: int = 10) -> list[str]:
        """Glob-based recursive file search."""
        results = []
        for p in Path(root).expanduser().rglob(pattern):
            results.append(str(p))
        return sorted(results)

    def grep(self, root: str, pattern: str, glob: str = "**/*",
             case_insensitive: bool = False) -> list[dict]:
        """Search file contents for a regex pattern."""
        flags = re.IGNORECASE if case_insensitive else 0
        compiled = re.compile(pattern, flags)
        hits = []
        for p in Path(root).expanduser().rglob(glob):
            if not p.is_file():
                continue
            try:
                for i, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
                    if compiled.search(line):
                        hits.append({"file": str(p), "line": i, "text": line.rstrip()})
            except Exception:
                pass
        return hits

    # ------------------------------------------------------------------ info
    def stat(self, path: str) -> dict:
        p = Path(path).expanduser().resolve()
        s = p.stat()
        return {
            "path":  str(p),
            "size":  s.st_size,
            "mtime": s.st_mtime,
            "is_dir": p.is_dir(),
            "is_file": p.is_file(),
            "mode":  oct(s.st_mode),
        }

    def checksum(self, path: str, algorithm: str = "sha256") -> str:
        h = hashlib.new(algorithm)
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    # ------------------------------------------------------------------ dir
    def list_dir(self, path: str = ".", show_hidden: bool = False) -> list[dict]:
        p = Path(path).expanduser().resolve()
        entries = []
        for item in sorted(p.iterdir()):
            if not show_hidden and item.name.startswith("."):
                continue
            entries.append({
                "name":   item.name,
                "type":   "dir" if item.is_dir() else "file",
                "size":   item.stat().st_size if item.is_file() else 0,
            })
        return entries

    def mkdir(self, path: str) -> None:
        Path(path).expanduser().mkdir(parents=True, exist_ok=True)
        logger.info("Created directory: %s", path)


fs = FileSystemSkill()
