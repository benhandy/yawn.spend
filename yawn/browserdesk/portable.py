"""Narrow distribution readers. Never send a supplied stream to pyexpat or zlib."""
import binascii
from io import BytesIO
import json
from struct import unpack_from
from xml.etree.ElementTree import Element
from zipfile import ZipFile

from evidence import tables
from pilot import finance


def _check(ok):
    if not ok:
        raise tables.Invalid(tables.FORMAT)


def _inflate(data, limit, *, gzip=False):
    from js import billingInflate
    return bytes(billingInflate(data, limit, gzip).to_py())


def gunzip(data):
    try:
        raw = _inflate(data, finance.MAX_BYTES, gzip=True)
        if raw:
            return raw
    except Exception:  # Never echo JS parser diagnostics or file contents.
        pass
    raise finance.Hold("Use one complete gzip member. Multiple reports or trailing data need separate review.")


class Workbook(ZipFile):
    """Use zipfile for directory metadata only. Check the exact envelope and
    member boundaries independently before allowing any part to be read."""

    def validate(self, data):
        end = len(data) - 22
        magic, disk, first, count, total, size, offset, comment = unpack_from('<4s4H2IH', data, end)
        entries = self.infolist()
        _check(magic == b'PK\x05\x06' and disk == first == comment == 0 and
               0 < count == total == len(entries) <= 256 and offset == self.start_dir == end - size)
        _check(sum(e.file_size for e in entries) <= 8_000_000)
        self.parts = {}
        position = 0
        for entry in sorted(entries, key=lambda item: item.header_offset):
            _check(position == entry.header_offset)
            header = unpack_from('<4s5H3I2H', data, position)
            sig, _, flags, method, _, _, crc, packed, length, namesize, extra = header
            _check(sig == b'PK\x03\x04' and flags == entry.flag_bits and not flags & ~0x80e and
                   method == entry.compress_type and method in (0, 8))
            position += 30
            _check(data[position:position + namesize] == entry.orig_filename.encode('ascii'))
            position += namesize + extra
            start = position
            position += entry.compress_size
            _check(position <= offset)
            self.parts[entry] = data[start:position]
            if entry.is_dir():
                _check(entry.file_size == 0)
                with self.open(entry):
                    pass
            if flags & 8:
                _check((crc, packed, length) == (0, 0, 0))
                if data[position:position + 4] == b'PK\x07\x08':
                    position += 4
                crc, packed, length = unpack_from('<3I', data, position)
                position += 12
            _check((crc, packed, length) == (entry.CRC, entry.compress_size, entry.file_size))
        _check(position == offset)

    def open(self, info):
        raw = self.parts[info]
        if info.compress_type == 8:
            raw = _inflate(raw, info.file_size)
        _check(len(raw) == info.file_size and binascii.crc32(raw) == info.CRC)
        return BytesIO(raw)

    @staticmethod
    def xml_events(data):
        from js import billingXML
        stack = []
        for event in json.loads(billingXML(data.decode('utf-8-sig'))):
            if event is None:
                yield 'end', stack.pop()
            elif isinstance(event, str):
                parent = stack[-1]
                if len(parent):
                    parent[-1].tail = (parent[-1].tail or '') + event
                else:
                    parent.text = (parent.text or '') + event
            else:
                name, pairs = event
                node = Element(name, dict(pairs))
                if stack:
                    stack[-1].append(node)
                stack.append(node)
                yield 'start', node


def read(data):
    try:
        with Workbook(BytesIO(data)) as archive:
            archive.validate(data)
            return tables._workbook(archive)
    except (tables.Invalid, TimeoutError):
        raise
    except Exception:
        raise tables.Invalid(tables.FORMAT) from None
