"""Synthetic provider service, deliberately confined to loopback."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
import unittest
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import ProxyHandler, build_opener

from . import cost_pages as api

START = 1767225600
POLICY = dict(start="2026-01-01", end="2026-01-31", scope="Example", kind="USD")


def fixture():
    pages = []
    for i in range(2):
        row = dict(object="organization.costs.result", amount=dict(currency="usd", value=12.34),
                   project_id=None, line_item=None)
        start = START + 86400*i
        bucket = dict(object="bucket", start_time=start, end_time=start+86400, results=[row])
        pages.append(dict(page="second" if i else None, response=dict(object="page", data=[bucket],
                          has_more=not i, next_page=None if i else "second")))
    return dict(scope="Example", start_time=START, end_time=START+172800, pages=pages)


class Costs(unittest.TestCase):
    def test_local_service(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlparse(self.path)
                params = parse_qs(url.query)
                requests.append((url.path, params))
                page = int(params.get("page") == ["second"])
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(fixture()["pages"][page]["response"]).encode())

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            def fetch(method, path, params):
                self.assertEqual(method, "GET")
                url = f"http://127.0.0.1:{server.server_port}{path}?{urlencode(params)}"
                with build_opener(ProxyHandler({})).open(url, timeout=3) as response:
                    return api.decode(response.read(65537))

            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                rows = api.collect(POLICY, START+172800, fetch)
            finally:
                server.shutdown()
                worker.join()
        params = dict(start_time=[str(START)], end_time=[str(START+172800)], bucket_width=["1d"], limit=["31"])
        self.assertEqual(requests, [("/v1/organization/costs", p) for p in (params, params | dict(page=["second"]))])
        self.assertEqual(rows, [["2026-01-01", "12.34"], ["2026-01-02", "12.34"]])
        self.assertEqual(rows, api.parse(json.dumps(fixture()).encode(), POLICY))

    def test_atomic_holds(self):
        raw = json.dumps(fixture())
        changes = [('12.34', v) for v in ['true', '-1', '1e2', 'NaN', '0.005', '"1"', 'null', '0,"value":1']]
        changes += [('usd', 'eur'), ('Example', 'Other'), ('second', 'changed'),
                    ('"project_id": null', '"project_id": "mixed"'), ('"has_more": true', '"has_more": 1'),
                    ('"results": [', '"results": [{},'), ('1767312000', '1767312001')]
        for old, new in changes:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                api.parse(raw.replace(old, new, 1).encode(), POLICY)
        with self.assertRaises(ValueError):
            api.parse(raw.encode(), POLICY | dict(kind="credits"))
