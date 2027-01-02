"""Check the final file independently of the static inventory validator."""
from base64 import b64encode
from hashlib import sha256
import re
from unittest import TestCase

from public.portable import render


class Portable(TestCase):
    def test_standalone_content_and_budget(self):
        data = render()
        self.assertEqual(data, render())
        self.assertLess(len(data), 230000)
        page = data.decode()
        self.assertNotRegex(page, r'(?i)https?://|localhost|/login/|/signup/|@app|<form|<iframe|<script src')
        self.assertIn("default-src 'none'", page)
        for block in re.findall(r"<(?:style|script)>(.*?)</(?:style|script)>", page, re.S):
            expected = b64encode(sha256(block.encode()).digest()).decode()
            self.assertIn(f"'sha256-{expected}'", page)
        self.assertEqual(page.count("data-pair="), 3)
        self.assertEqual(page.count("data:text/plain;base64,"), 2)
        self.assertIn("Provider 2 = A02", page)
        self.assertIn("Provider 2 = A03", page)
