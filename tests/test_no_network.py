# SPDX-License-Identifier: BSD-3-Clause
import json
import socket
import urllib.request

import pytest

from tests.conftest import NetworkReached


class TestNoNetwork:
    def test_a_host_beyond_refused(self):
        with pytest.raises(NetworkReached, match=r"`example\.org`"):
            urllib.request.urlopen("https://example.org", timeout=1)

    def test_a_context_named_but_not_held_refused(self):
        rdflib = pytest.importorskip("rdflib")
        document = {"@context": "https://w3id.org/whyqd/formats/2.0/context.jsonld", "name": "rates"}
        with pytest.raises(NetworkReached, match=r"`w3id\.org`"):
            rdflib.Graph().parse(data=json.dumps(document), format="json-ld")

    def test_loopback_open(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listening:
            listening.bind(("127.0.0.1", 0))
            listening.listen(1)
            with socket.create_connection(listening.getsockname(), timeout=1):
                pass
