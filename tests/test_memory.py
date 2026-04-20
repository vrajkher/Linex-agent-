import pytest
from hermes.memory.short_term import ShortTermMemory
from hermes.memory.long_term import LongTermMemory


class TestShortTermMemory:

    def test_store_and_retrieve(self):
        mem = ShortTermMemory(max_entries=10)
        mem.store("user", "hello")
        mem.store("agent", "hi there")
        entries = mem.retrieve(10)
        assert len(entries) == 2
        assert entries[0].role == "user"

    def test_ring_buffer_eviction(self):
        mem = ShortTermMemory(max_entries=3)
        for i in range(5):
            mem.store("user", f"msg {i}")
        assert len(mem) == 3
        assert mem.last().content == "msg 4"

    def test_as_messages(self):
        mem = ShortTermMemory()
        mem.store("user", "question")
        mem.store("agent", "answer")
        msgs = mem.as_messages()
        roles = [m["role"] for m in msgs]
        assert "user" in roles
        assert "assistant" in roles

    def test_clear(self):
        mem = ShortTermMemory()
        mem.store("user", "data")
        mem.clear()
        assert len(mem) == 0


class TestLongTermMemory:

    def test_store_and_retrieve(self, tmp_path):
        mem = LongTermMemory("test", base_dir=tmp_path)
        mem.store("user", "long term data")
        records = mem.retrieve_all()
        assert len(records) == 1
        assert records[0]["content"] == "long term data"

    def test_search(self, tmp_path):
        mem = LongTermMemory("search_test", base_dir=tmp_path)
        mem.store("user", "install nginx web server")
        mem.store("user", "python script execution")
        results = mem.search("nginx")
        assert len(results) == 1

    def test_recent(self, tmp_path):
        mem = LongTermMemory("recent_test", base_dir=tmp_path)
        for i in range(5):
            mem.store("user", f"entry {i}")
        r = mem.recent(3)
        assert len(r) == 3
        assert r[-1]["content"] == "entry 4"
