"""Read-only page locator for selectable text. Never returns an acceptable invoice."""
from io import BytesIO
import re

from evidence.ingest import check

LABEL = re.compile(r"(?:invoice (?:number|id|no\.?)|billing period|service period|"
                   r"invoice total|total before tax|total tax|tax|subtotal|amount due|"
                   r"total amount|discount|credit|previous balance|payment received)\b", re.I)
CONTROL = re.compile(r"(?:USD\s+|\$)\s*[0-9][0-9,]*(?:\.[0-9]+)?", re.I)


def locate(raw):
    from pypdf import PdfReader
    try:
        doc = PdfReader(BytesIO(raw), strict=True)
        check(not doc.is_encrypted and 1 <= len(doc.pages) <= 12)
        hits, empty, size = [], [], 0
        for page, source in enumerate(doc.pages, 1):
            text = source.extract_text()
            size += len(text)
            check(size <= 200_000)
            if not text.strip():
                empty.append(page)
            for n, line in enumerate(text.splitlines(), 1):
                match = LABEL.search(line)
                if match:
                    # No free text, account identifiers or addresses are echoed.
                    amounts = CONTROL.findall(line[match.end():])
                    hits.append(dict(page=page, line=n, label=match[0],
                                     amount=amounts[0] if len(amounts) == 1 and len(amounts[0]) < 35
                                     and not any(c in line for c in "()-−") else "Check the page"))
                    check(len(hits) <= 150)
        return dict(pages=len(doc.pages), hints=hits, empty=empty)
    except Exception:
        raise ValueError("Use an unencrypted text PDF of up to 12 pages with simple selectable text. "
                         "For a comparison request the original invoice summary JSON.") from None
