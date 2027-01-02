"""Lossless service detail plus a separate issuer-printed control. Never infer a total."""
from hashlib import sha256
from io import StringIO
import csv

from pilot import finance
from . import close_math


def read(raw):
    if not raw.removeprefix(b"\xef\xbb\xbf").startswith(close_math.HEADER.encode()):
        return finance.parse(raw, "csv")
    try:
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").removesuffix("\n")
        detail, control = text.rsplit("\n", 1)
        fields = control.split(",")
        if fields[:-1] != ",,,,,,USD,,,Total,".split(","):
            raise finance.Hold("Request the issuer’s separate USD Total as the final statement row.")
        source = close_math.parse(detail, "statement")
    except (csv.Error, UnicodeError):
        raise finance.Hold("Check statement CSV quoting and encoding.") from None
    except ValueError as exc:
        raise finance.Hold(str(exc)) from None
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["date", "provider", "amount", "currency"])
    for row in source["rows"]:
        writer.writerow([row["date"], row["provider"], row["amount"], "USD"])
    writer.writerow(["", "Total", fields[-1], "USD"])
    data = finance.parse(stream.getvalue().encode(), "csv")
    return dict(data, service=detail, statement_hash=sha256(raw).hexdigest(),
                identity={k: source[k] for k in ("account", "scope", "document")})
