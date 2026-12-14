"""馆员同权限并发开项目。只跑本地假件。"""
import os
from pathlib import Path
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from librarian import core


def check(fail):
    start = threading.Event()
    joined = threading.Event()
    client = SimpleNamespace(supabase_key="test", supabase_url="https://fixture.invalid/")
    calls = []

    def fetch(sb):
        calls.append(sb)
        if len(calls) == 1:
            start.set()
            assert joined.wait(3)
            if fail:
                raise ValueError("fixture")
        return [{"row": [len(calls)]}]

    with patch.dict(os.environ, SUPABASE_SERVICE_ROLE_KEY="test", SUPABASE_URL=client.supabase_url), \
            patch.object(core, "fetch_candidates", fetch), ThreadPoolExecutor(2) as pool:
        first = pool.submit(core._read_shelf, client)
        assert start.wait(2)
        pending = next(iter(core._SHELF_READS.values()))
        wait = pending.done.wait

        def waiting(timeout):
            joined.set()
            return wait(timeout)

        with patch.object(pending.done, "wait", waiting):
            other = SimpleNamespace(supabase_key="other", supabase_url=client.supabase_url)
            assert core._read_shelf(other) == [{"row": [2]}]
            value = core._read_shelf(client)
        if fail:
            assert isinstance(first.exception(), ValueError) and value == [{"row": [3]}]
        else:
            assert value == first.result() and len(calls) == 2
            first.result()[0]["row"].append(0)
            assert value == [{"row": [2]}]
        assert not core._SHELF_READS
        assert core._read_shelf(client) != value


if __name__ == "__main__":
    check(False)
    check(True)
    print("OK: overlap, scope, no alias, next read, failure recovery")
