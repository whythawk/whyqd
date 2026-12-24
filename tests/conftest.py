# SPDX-License-Identifier: BSD-3-Clause
"""Every test reads what is held: a test that reaches beyond this machine fails, naming the host, so a fetch nobody
meant is found where it happens. A test serving files to itself does so on the loopback address, which stays open."""

import shlex
import shutil
import socket
from pathlib import Path

import polars as pl
import pytest
from click.testing import CliRunner
from polars.testing import assert_frame_equal

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetworkReached(RuntimeError):
    """A test reached for a host beyond this machine. Not an `OSError`, so no handler for a failed fetch can take it for
    one and let the test pass."""


def refused(host) -> NetworkReached:
    return NetworkReached(
        f"A test reached for `{host}`. Tests read stored copies; serve a file on the loopback address where a fetch is "
        "the point."
    )


@pytest.fixture(scope="session", autouse=True)
def no_network():
    lookup, connect = socket.getaddrinfo, socket.socket.connect

    def guarded_lookup(host, *args, **kwargs):
        if host not in LOOPBACK:
            raise refused(host)
        return lookup(host, *args, **kwargs)

    def guarded_connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if self.family in (socket.AF_INET, socket.AF_INET6) and host not in LOOPBACK:
            raise refused(host)
        return connect(self, address)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket, "getaddrinfo", guarded_lookup)
        patch.setattr(socket.socket, "connect", guarded_connect)
        yield


class Shell:
    """A folder of files, and the command lines a person types there."""

    def put(self, path: Path, name: str) -> None:
        shutil.copy(path, name)

    def write(self, name: str, lines: list[str]) -> None:
        Path(name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def __call__(self, lines: str, code: int = 0) -> str:
        """Run each line, its words split as a shell splits them, and return what the last one printed. Each must end
        with `code`, and hold nothing a shell would change."""
        # Not at the head of the file: every test module would load the command line
        from whyqd.cli import whyqd

        for line in lines.strip().splitlines():
            assert not set("$`\\!") & set(line), f"A shell would change: {line}"
            command, *words = shlex.split(line)
            assert command == "whyqd", line
            result = CliRunner().invoke(whyqd, words)
            assert result.exit_code == code, f"{line}\n{result.output}"
        return result.output

    def same(self, name: str, output: Path) -> None:
        """The file here holds what `output`, written by the library, holds: a CSV byte for byte, any other value for
        value and type for type."""
        if output.suffix == ".csv":
            assert Path(name).read_bytes() == output.read_bytes()
        else:
            assert_frame_equal(pl.read_parquet(name), pl.read_parquet(output))


@pytest.fixture
def shell(tmp_path, monkeypatch) -> Shell:
    monkeypatch.chdir(tmp_path)
    return Shell()
