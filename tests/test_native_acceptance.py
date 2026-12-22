"""Self-test the disposable native fixture with Python, not Unity/Unreal."""
import sys
import unittest

from tools.native_acceptance import run_native_command


class NativeAcceptanceFixtureTests(unittest.TestCase):
    def test_fixture_verifies_one_advance_and_backup(self):
        script = """
import os
from evercore.client import HostClient
port=int(os.environ["EVERCORE_HOST_PORT"])
writer=HostClient(os.environ["EVERCORE_HOST_TOKEN"],port)
reader=HostClient(os.environ["EVERCORE_HOST_READ_TOKEN"],port)
state=writer.query("status")
assert state["version"]==1 and state["revision"]==1
assert reader.query("status")["revision"]==1
assert writer.command(1,"advance",days=1)["revision"]==2
for client,revision,code in [(writer,1,409),(reader,2,403)]:
    try:
        client.command(revision,"advance",days=1)
    except ValueError as exc:
        assert str(code) in str(exc)
    else:
        raise AssertionError("Unexpected mutation")
"""
        result = run_native_command([sys.executable, "-c", script], 20)
        self.assertEqual((result["fixture"], result["day"], result["revision"], result["backup"]),
                         ("PASS", 1, 2, "verified"))

    def test_fixture_rejects_false_pass_without_mutation(self):
        with self.assertRaisesRegex(RuntimeError, "expected one-day advance"):
            run_native_command([sys.executable, "-c", "pass"], 20)
