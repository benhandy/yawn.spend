"""Independently check the downloaded monthly ZIP against original fixture bytes."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def verify(corpus, results):
    controls = json.loads((corpus / "controls.json").read_text())
    expected = {v["csv"]: (k, v) for k, v in controls.items() if k.startswith("cedar-")}
    bundle, = results.glob("monthly-*.zip")
    with ZipFile(bundle) as z:
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["schema"] == "yawn.monthly.v1"
        assert len(set(z.namelist())) == len(z.namelist()) == 23
        assert set(manifest["files"]) == set(z.namelist()) - {"manifest.json"}
        for name, info in manifest["files"].items():
            data = z.read(name)
            assert len(data) == info["bytes"] and sha256(data).hexdigest() == info["sha256"]

        def records(name):
            return [json.loads(line) for line in z.read(name+".jsonl").splitlines()]

        events = records("decisions")
        assert len(records("investigations")) == 3
        assert len(records("findings")) == 4
        assert len([e for e in events if e["kind"] == "returned"]) == 2
        closed = [e for e in events if e["kind"] == "closed"]
        assert len(closed) == 5
        reviewed = set()
        for event in closed:
            detail = event["detail"]
            assert event["watch_id"] == manifest["workspace"]
            assert detail["reviewer"] != event["actor"]
            prefix = f'issues/{event["issue"]}'
            issue = json.loads(z.read(prefix + ".json"))
            content = z.read(prefix + ".txt")
            assert (results / (issue["identifier"]+".txt")).read_bytes() == content
            assert sha256(content).hexdigest() == detail["document_sha256"]
            review = issue["review"]
            evidence = json.loads(z.read(f"reviews/{review}/evidence.json"))
            assert evidence["watch_id"] == manifest["workspace"]
            assert detail["source"]["digest"] == evidence["summary"]["digest"]
            source, = evidence["summary"]["sources"]
            key, control = expected[source["digest"]]
            reviewed.add(key)
            for extension, label in [("csv", "csv"), ("json", "invoice")]:
                assert sha256((corpus / (key+"."+extension)).read_bytes()).hexdigest() == control[label]
            assert detail["source"]["invoice"] == control["invoice"]
            rows = records(f"reviews/{review}/rows")
            assert len(rows) == control["rows"]
            assert sum(Decimal(r[5]) for r in rows) == Decimal(control["total"])
        assert reviewed == {k for k, _ in expected.values()}
    print("Verified every monthly archive entry, four revisions, five exact issues and two returns.")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
