"""
Tests for AI tool definitions and ToolExecutor.
These run without a real API key — ToolExecutor is tested via direct calls.
"""

import pytest
from hermes.ai.tool_definitions import TOOLS, TOOL_MAP
from hermes.ai.claude_client import AIEngine, ToolExecutor


class TestToolDefinitions:

    def test_all_tools_have_required_fields(self):
        for t in TOOLS:
            assert "name" in t
            assert "description" in t
            assert "input_schema" in t

    def test_tool_map_complete(self):
        for t in TOOLS:
            assert t["name"] in TOOL_MAP

    def test_required_tools_present(self):
        required = {"run_shell", "read_file", "write_file", "list_processes",
                    "system_status", "network_ping", "git_command", "schedule_cron"}
        names = {t["name"] for t in TOOLS}
        assert required.issubset(names)

    def test_no_duplicate_names(self):
        names = [t["name"] for t in TOOLS]
        assert len(names) == len(set(names))


class TestAIEngineOffline:

    def test_not_available_without_key(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        te = ToolExecutor()
        engine = AIEngine(te)
        assert not engine.available

    def test_think_returns_empty_when_offline(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        te = ToolExecutor()
        engine = AIEngine(te)
        result = engine.think("what is the system load?")
        assert result == ""


class TestToolExecutor:

    @pytest.fixture
    def te(self):
        return ToolExecutor()

    def test_run_shell(self, te):
        result = te.execute("run_shell", {"command": "echo tool_test"})
        assert "tool_test" in result

    def test_system_status(self, te):
        import json
        result = te.execute("system_status", {})
        data = json.loads(result)
        assert "cpu_percent" in data

    def test_list_processes(self, te):
        result = te.execute("list_processes", {})
        assert "PID=" in result

    def test_write_and_read_file(self, te, tmp_path):
        p = str(tmp_path / "ai_test.txt")
        te.execute("write_file", {"path": p, "content": "hello from AI"})
        result = te.execute("read_file", {"path": p})
        assert "hello from AI" in result

    def test_find_files(self, te, tmp_path):
        (tmp_path / "a.py").write_text("x")
        result = te.execute("find_files", {"root": str(tmp_path), "pattern": "*.py"})
        assert "a.py" in result

    def test_unknown_tool(self, te):
        result = te.execute("nonexistent_tool", {})
        assert "Unknown tool" in result or "ERROR" in result

    def test_network_ping(self, te):
        result = te.execute("network_ping", {"host": "127.0.0.1", "count": 1})
        assert result  # non-empty

    def test_memory_search_no_mem(self, te):
        result = te.execute("memory_search", {"query": "test"})
        assert result  # either results or "not available"
