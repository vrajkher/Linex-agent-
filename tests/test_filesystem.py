import pytest
import tempfile
import os
from pathlib import Path
from hermes.skills.file_system import FileSystemSkill


@pytest.fixture
def tmp(tmp_path):
    return tmp_path


@pytest.fixture
def skill():
    return FileSystemSkill()


class TestFileSystemSkill:

    def test_write_and_read(self, skill, tmp):
        p = str(tmp / "test.txt")
        skill.write(p, "hello world\n")
        assert skill.read(p) == "hello world\n"

    def test_append(self, skill, tmp):
        p = str(tmp / "append.txt")
        skill.write(p, "line1\n")
        skill.append(p, "line2\n")
        assert skill.read(p) == "line1\nline2\n"

    def test_replace(self, skill, tmp):
        p = str(tmp / "replace.txt")
        skill.write(p, "foo bar foo")
        n = skill.replace(p, "foo", "baz")
        assert n == 2
        assert skill.read(p) == "baz bar baz"

    def test_find(self, skill, tmp):
        (tmp / "a.py").write_text("x")
        (tmp / "b.py").write_text("x")
        (tmp / "c.txt").write_text("x")
        results = skill.find(str(tmp), "*.py")
        assert len(results) == 2

    def test_grep(self, skill, tmp):
        (tmp / "file.py").write_text("import os\nimport sys\n")
        hits = skill.grep(str(tmp), "import")
        assert len(hits) == 2

    def test_stat(self, skill, tmp):
        p = tmp / "stat.txt"
        p.write_text("data")
        info = skill.stat(str(p))
        assert info["size"] == 4
        assert info["is_file"]

    def test_checksum(self, skill, tmp):
        p = str(tmp / "ck.txt")
        skill.write(p, "hello")
        h = skill.checksum(p)
        assert len(h) == 64  # sha256

    def test_list_dir(self, skill, tmp):
        (tmp / "visible.txt").write_text("x")
        (tmp / ".hidden").write_text("x")
        entries = skill.list_dir(str(tmp), show_hidden=False)
        names = [e["name"] for e in entries]
        assert "visible.txt" in names
        assert ".hidden" not in names

    def test_delete_requires_confirm(self, skill, tmp):
        p = str(tmp / "del.txt")
        skill.write(p, "x")
        with pytest.raises(PermissionError):
            skill.delete(p, confirm=False)

    def test_delete_with_confirm(self, skill, tmp):
        p = str(tmp / "del2.txt")
        skill.write(p, "x")
        skill.delete(p, confirm=True)
        assert not Path(p).exists()
