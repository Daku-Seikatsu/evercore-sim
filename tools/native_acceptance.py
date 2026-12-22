"""Disposable native-client acceptance host, not an engine compatibility claim."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading

from evercore import Scenario, World
from evercore.host import Host, make_server
from evercore.journal import JournalStore


def run_native_command(command, timeout=180):
    """Run a trusted client smoke executable and verify its one-day transaction."""
    if not command or type(timeout) is not int or not 1 <= timeout <= 600:
        raise ValueError("A trusted native command and timeout of 1–600 seconds are required")
    with tempfile.TemporaryDirectory(prefix="evercore-native-") as directory:
        path = Path(directory)
        expected = World(Scenario.demo(), seed=42)
        store = JournalStore(path / "world.db")
        store.create(expected)
        expected.advance(1)
        host = Host(store)
        writer, reader = secrets.token_hex(32), secrets.token_hex(32)
        with make_server(host, writer, 0, read_token=reader) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                port = str(server.server_port)
                env = {**os.environ, "EVERCORE_HOST_PORT": port,
                       "EVERCORE_HOST_TOKEN": writer, "EVERCORE_HOST_READ_TOKEN": reader}
                argv = [port if value == "@PORT@" else value for value in command]
                subprocess.run(argv, env=env, check=True, timeout=timeout)
            finally:
                server.shutdown()
                thread.join()
        restored, revision = store.load()
        if (host.commands != 1 or revision != 2 or host.revision != 2 or restored.day != 1
                or restored.digest() != expected.digest() or host.world.digest() != expected.digest()):
            raise RuntimeError("Native fixture did not commit exactly the expected one-day advance")
        backup = store.backup(path / "backup.db")
        if backup != {"day": 1, "revision": 2, "digest": expected.digest()}:
            raise RuntimeError("Native fixture backup mismatch")
        return {"fixture": "PASS", "day": 1, "revision": 2,
                "digest": expected.digest(), "backup": "verified"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="trusted native smoke executable and arguments after --")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    print(json.dumps(run_native_command(command, args.timeout), indent=2))


if __name__ == "__main__":
    main()
