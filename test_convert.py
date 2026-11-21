import tempfile
import unittest
from pathlib import Path

from convert import file_sha256, unique_names


class UniqueNamesTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.aliases = root / "aliases"
        self.aliases.mkdir()
        self.x = {}
        # Four files named x.pdf: a and c are byte-identical, d is a git-lfs stub.
        for folder, body in [("a", b"%PDF-1 A"), ("b", b"%PDF-1 B"), ("c", b"%PDF-1 A"), ("d", b"version https://git-lfs")]:
            (root / folder).mkdir()
            self.x[folder] = root / folder / "x.pdf"
            self.x[folder].write_bytes(body)
        self.pdfs = [self.x[k] for k in "abcd"]

    def alias(self, folder):
        return self.aliases / f"x-{file_sha256(self.x[folder])[:8]}.pdf"

    def test_distinct_pdf_with_same_name_gets_its_own_stem(self):
        named = unique_names(self.pdfs, {}, self.aliases)
        self.assertEqual(named, [self.x["a"], self.alias("b"), self.x["d"]])
        self.assertEqual(self.alias("b").readlink(), self.x["b"])

    def test_tracked_source_keeps_the_plain_stem(self):
        tracking = {"x": {"status": "success", "source_pdf": str(self.x["b"])}}
        named = unique_names(self.pdfs, tracking, self.aliases)
        self.assertEqual(named, [self.alias("a"), self.x["b"], self.x["d"]])


if __name__ == "__main__":
    unittest.main()
