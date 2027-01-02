"""Bounded seekable views of an upload. No extraction directory or nested archives."""
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import stat
import struct
import zipfile
import zlib

from evidence.ingest import check

MAGIC = b"YAWN-FILES-1\n"
MAX_PARTS = 32
MAX_EXPANDED = 320_000_000
MAX_DIRECTORY = 128_000
CORRUPT = "Incomplete or unreadable archive. Download the original files again."
LIMIT = "This delivery exceeds the local expansion limit. No partial totals were saved."


def safe(path):
    check(isinstance(path, str) and 0 < len(path) <= 1024 and path.isprintable()
          and not any(c in path for c in "\\:") and all(
              x and x.strip() == x and x not in (".", "..") and len(x) <= 255 for x in path.split("/")),
          "Check the report paths. Use the original download without hidden or relative paths.")
    return path.rsplit("/", 1)[-1]


@dataclass
class Part:
    name: str
    source: object
    offset: int
    size: int
    expanded: int = 0
    digest: str = ""
    member: str = ""

    def blocks(self):
        self.source.seek(self.offset)
        remaining = self.size
        while remaining:
            block = self.source.read(min(65536, remaining))
            check(block, CORRUPT)
            remaining -= len(block)
            yield block

    def header(self):
        self.source.seek(self.offset)
        return self.source.read(min(4, self.size))

    def encoding(self):
        prefix = self.header()
        if prefix.startswith(b"\x1f\x8b"):
            return "GZIP"
        if prefix.startswith(b"PK"):
            return "ZIP"
        return "CSV"

    def sha(self):
        if not self.digest:
            h = sha256()
            for block in self.blocks():
                h.update(block)
            self.digest = h.hexdigest()
        return self.digest


def select(source, size, name, *, pair=False):
    source.seek(0)
    if source.read(len(MAGIC)) != MAGIC:
        return [Part(name, source, 0, size)]
    line = source.readline(32000)
    check(line.endswith(b"\n"), CORRUPT)
    inputs = json.loads(line.decode("utf8"))
    check(isinstance(inputs, list) and 1 <= len(inputs) <= MAX_PARTS+1+int(pair),
          "Choose up to 32 report files and one manifest." + (" Include at most one invoice." if pair else ""))
    offset = source.tell()
    parts = []
    for item in inputs:
        check(isinstance(item, list) and len(item) == 2 and type(item[1]) is int
              and item[1] > 0 and safe(item[0]) == item[0], CORRUPT)
        parts.append(Part(item[0], source, offset, item[1]))
        offset += item[1]
    check(offset == size, CORRUPT)
    return parts


def zip_payload(part):
    # Only single-member ZIP reports. Bound central metadata BEFORE ZipFile
    # enumerates it. Check both headers and exact payload boundaries.
    check(part.size >= 22, CORRUPT)
    source = part.source
    source.seek(part.offset + part.size - 22)
    end = source.read(22)
    magic, disk, start, here, count, size, pos, comment = struct.unpack("<4s4H2IH", end)
    check(magic == b"PK\x05\x06" and disk == start == comment == 0 and here == count == 1
          and 46 <= size <= MAX_DIRECTORY and pos + size + 22 == part.size,
          "Each ZIP must contain just one CSV. Select separate original partitions with their manifest.")
    source.seek(part.offset + pos)
    directory = source.read(size)
    check(directory.startswith(b"PK\x01\x02") and 46+sum(struct.unpack_from("<3H", directory, 28)) == size
          and directory[42:46] == bytes(4), CORRUPT)
    # Parse only the bounded directory. The payload stays in the original descriptor.
    with zipfile.ZipFile(io.BytesIO(directory + end[:16] + bytes(4) + end[20:])) as archive:
        info, = archive.infolist()
    mode = info.external_attr >> 16
    check(info.orig_filename == info.filename and safe(info.filename).lower().endswith(".csv")
          and stat.S_IFMT(mode) in (0, stat.S_IFREG) and not info.external_attr & 16
          and info.compress_type in (0, 8) and not info.flag_bits & ~0x80e
          and info.header_offset == 0 and info.volume == 0 and info.file_size <= MAX_EXPANDED,
          "Use one ordinary CSV inside each unencrypted ZIP. No folders, links or nested archives.")
    source.seek(part.offset)
    header = source.read(30)
    check(header[:4] == b"PK\x03\x04" and header[6:10] == directory[8:12], CORRUPT)
    n, extra = struct.unpack_from("<HH", header, 26)
    check(n == struct.unpack_from("<H", directory, 28)[0] and source.read(n) == directory[46:46+n], CORRUPT)
    offset = 30 + n + extra
    gap = pos - offset - info.compress_size
    if info.flag_bits & 8:
        check(gap in (12, 16) and header[14:26] in (bytes(12), directory[16:28]), CORRUPT)
        source.seek(part.offset + pos - gap)
        check(source.read(gap) == (b"PK\x07\x08" if gap == 16 else b"") + directory[16:28], CORRUPT)
    else:
        check(gap == 0 and header[14:26] == directory[16:28], CORRUPT)
    part.member = info.filename
    return Part(info.filename, source, part.offset+offset, info.compress_size), info


def unpack(part):
    method = part.encoding()
    payload, info = zip_payload(part) if method == "ZIP" else (part, None)
    decoder = (zlib.decompressobj(31) if method == "GZIP" else
               zlib.decompressobj(-15) if info and info.compress_type else None)
    crc = 0
    for block in payload.blocks():
        while block:
            if decoder:
                data = decoder.decompress(block, 65536)
                check(not decoder.unused_data, "Extra compressed data found. Supply one stream per file.")
                block = decoder.unconsumed_tail
            else:
                data, block = block, None
            if info:
                crc = zlib.crc32(data, crc)
            if data:
                yield data
    check(not decoder or decoder.eof, CORRUPT)
    if info:
        check(crc == info.CRC and part.expanded == info.file_size, CORRUPT)


class Expansion:
    def __init__(self, *, local=False):
        self.total = 0
        self.limit = 768_000_000 if local else MAX_EXPANDED

    def preflight(self, plan):
        # GZIP ISIZE gives a lower bound only (modulo 2**32). An over-limit
        # value can reject early. Small or wrapped values cannot waive the
        # streaming byte cap, integrity check or the single-stream rule.
        minimum = 0
        for part, _ in plan:
            if part.encoding() == "GZIP" and part.size >= 18:
                part.source.seek(part.offset + part.size - 4)
                lower = int.from_bytes(part.source.read(4), "little")
                check(lower <= max(1_000_000, part.size * 500), LIMIT)
                minimum += lower
        check(minimum <= self.limit, LIMIT)

    def lines(self, part):
        buf = b""
        for data in unpack(part):
            self.total += len(data)
            part.expanded += len(data)
            check(self.total <= self.limit and part.expanded <= max(1_000_000, part.size * 500), LIMIT)
            *chunks, buf = (buf + data).split(b"\n")
            check(len(buf) <= 1_000_000, "A CSV row exceeds 1 MB.")
            for line in chunks:
                yield line + b"\n"
        if buf:
            yield buf
