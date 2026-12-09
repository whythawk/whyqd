# SPDX-License-Identifier: BSD-3-Clause
"""Every test reads what is held: a test that reaches beyond this machine fails, naming the host, so a fetch nobody
meant is found where it happens. A test serving files to itself does so on the loopback address, which stays open."""

import socket

import pytest

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetworkReached(RuntimeError):
    """A test reached for a host beyond this machine. Not an `OSError`, so no handler for a failed fetch can take it for
    one and let the test pass."""


def refused(host) -> NetworkReached:
    return NetworkReached(
        f"A test reached for `{host}`. Tests read held copies; serve a file on the loopback address where a fetch is "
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
