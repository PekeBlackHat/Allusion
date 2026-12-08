import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from allusion import AllusionAgent, SearchResult


def pdf_bytes(texts, password=None):
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password is not None:
        writer.encrypt(password)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class PdfFetchTests(unittest.TestCase):
    def setUp(self):
        self.agent = AllusionAgent(delay_seconds=0)
        self.result = SearchResult(title="Research paper", url="https://example.org/paper")

    def fetch(self, raw, content_type="application/pdf"):
        response = Mock()
        response.url = self.result.url
        response.headers = {"Content-Type": content_type}
        response.content = raw
        response.text = raw.decode("utf-8", errors="replace")
        mocked = patch("allusion.public_get", return_value=response)
        mocked.start()
        self.addCleanup(mocked.stop)
        return self.agent.fetch_text(self.result)

    def test_multiple_pages_are_ranked_and_reported(self):
        raw = pdf_bytes(["Experimental prototype research. " * 10, "Distinct second page evidence."])
        doc = self.fetch(raw)
        self.assertEqual(doc.status, "ok")
        self.assertIn("Distinct second page evidence", doc.text)
        self.assertTrue(doc.keywords)
        self.assertGreater(doc.niche_score, 0)
        with patch.object(self.agent, "search", return_value=[self.result]):
            report = self.agent.explore("experimental research")
        self.assertEqual(report.sources[0].text, doc.text)
        self.assertIn(self.result.url, report.markdown)

    def test_signature_detection_without_pdf_url_or_mime(self):
        for mime in ("application/octet-stream", "text/plain", ""):
            with self.subTest(mime=mime):
                doc = self.fetch(pdf_bytes(["Readable evidence"]), mime)
                self.assertEqual(doc.status, "thin_text")
                self.assertIn("Readable evidence", doc.text)

    def test_password_protected_pdf_is_skipped(self):
        doc = self.fetch(pdf_bytes(["Private text"], password="secret"))
        self.assertEqual(doc.status, "skipped")
        self.assertIn("Password-protected", doc.niche_reasons[0])

    def test_empty_password_pdf_is_readable(self):
        doc = self.fetch(pdf_bytes(["Public text"], password=""))
        self.assertEqual(doc.status, "thin_text")

    def test_textless_pdf_is_skipped_with_ocr_explanation(self):
        doc = self.fetch(pdf_bytes([""]))
        self.assertEqual(doc.status, "skipped")
        self.assertIn("OCR", doc.niche_reasons[0])

    def test_malformed_pdf_does_not_abort_run(self):
        self.fetch(b"%PDF-1.7\ninvalid")
        with patch.object(self.agent, "search", return_value=[self.result]):
            report = self.agent.explore("research")
        self.assertEqual(report.sources[0].status, "parse_failed")
        self.assertTrue(any("parsed" in caution for caution in report.cautions))

    def test_text_limit(self):
        doc = self.fetch(pdf_bytes(["Research evidence. " * 600]))
        self.assertEqual(len(doc.text), 9000)

    def test_page_limit(self):
        doc = self.fetch(pdf_bytes([""] * 50 + ["Outside extraction limit"]))
        self.assertEqual(doc.status, "skipped")
        self.assertNotIn("Outside extraction limit", doc.text)

    def test_html_still_works_even_with_pdf_url(self):
        self.result.url += ".pdf"
        doc = self.fetch(b"<html><body><p>" + b"Research evidence. " * 30 + b"</p></body></html>", "text/html")
        self.assertEqual(doc.status, "ok")
        self.assertIn("Research evidence", doc.text)

    def test_other_binary_still_skipped(self):
        doc = self.fetch(b"\x89PNG\x00\x00", "image/png")
        self.assertEqual(doc.status, "skipped")


if __name__ == "__main__":
    unittest.main()
