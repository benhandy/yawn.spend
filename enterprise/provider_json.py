"""Lossless API numbers. Distinguish JSON numeric tokens from quoted strings."""
import json

from evidence.ingest import check, money
from .invoice_math import invalid_number, unique


class Number:
    def __init__(self, token):
        self.token = token


def decode(raw):
    check(0 < len(raw) <= 200_000, "Choose one original JSON response up to 200 KB.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                          parse_float=Number, parse_int=Number, parse_constant=invalid_number)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Request an original UTF-8 JSON response.") from None
    check(isinstance(data, dict), "Choose a single response object.")
    return data


def numeric(value):
    check(isinstance(value, Number), "Expected a JSON amount in the original number format.")
    return money(value.token)
