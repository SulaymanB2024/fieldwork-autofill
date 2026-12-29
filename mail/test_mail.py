"""Local boundary checks, kept separate from the synthetic classification scores."""
from contextlib import redirect_stdout, redirect_stderr
from email import policy
from email.message import EmailMessage
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

import classify


def raw(subject="Job application", body="We have received your application.", kind="plain"):
    msg = EmailMessage()
    msg["To"] = "Sensitive Example <private-canary@example.invalid>"
    msg["From"] = "Employer <test@example.invalid>"
    msg["Subject"] = subject
    msg.set_content(body, subtype=kind)
    return msg


def score(message):
    return classify.classify(message.as_bytes(policy=policy.SMTP))


class LocalBoundaryTests(unittest.TestCase):
    def test_only_explicit_files_no_path_or_message_data_printed(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            folder = Path(tmp)
            target = folder / "PrivateCandidateName.EML"
            target.write_bytes(raw().as_bytes())
            (folder / "do-not-read.eml").write_bytes(raw().as_bytes())
            missing = folder / "missing-secretemail.eml"
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                status = classify.main([target, missing])
            self.assertEqual(status, 1)
            self.assertEqual(errors.getvalue(), "")
            self.assertEqual([json.loads(x) for x in output.getvalue().splitlines()],
                             [{"item": 1, "category": "received"},
                              {"item": 2, "category": "unreadable"}])

    def test_nothing_fetched_or_opened(self):
        message = raw(body='<p>Application received.</p>'
                      '<img src="https://example.invalid/pixel">'
                      '<a href="https://example.invalid/start">Next</a>', kind="html")
        with patch.object(socket, "socket", side_effect=AssertionError("Network call")), \
             patch.object(urllib.request, "urlopen", side_effect=AssertionError("HTTP request")):
            self.assertEqual(score(message), "received")

    def test_inconsistent_alternatives_require_review(self):
        message = raw()
        message.add_alternative("<p>Your application was rejected</p>", subtype="html")
        self.assertEqual(score(message), "uncertain")

    def test_nested_forward_does_not_count(self):
        message = raw(subject="FYI", body="See attached.")
        message.add_attachment(raw())
        self.assertEqual(score(message), "uncertain")

    def test_html_footer_and_tracking_text(self):
        message = raw(body='<p>Follow up with our team.</p>'
                      '<div style="visibility: hidden">Your application was submitted.</div>'
                      '<div class="gmail_quote">Please complete a coding test.</div>'
                      '<img alt="Thank you for applying" src="https://example.invalid/a">',
                      kind="html")
        self.assertEqual(score(message), "uncertain")

    def test_empty_and_oversized_not_scored(self):
        self.assertEqual(classify.classify(b""), "unreadable")
        self.assertEqual(classify.classify(b"X" * (classify.MAX_BYTES + 1)), "unreadable")

    def test_negative_receipt_and_pending_step(self):
        message = raw(body="Your application has not been received.")
        self.assertEqual(score(message), "incomplete")
        message = raw(body="Your application will be received once payment is made.")
        self.assertEqual(score(message), "uncertain")

    def test_generic_document_requests_stay_uncertain(self):
        self.assertEqual(score(raw(subject="Checking in", body="Please upload your documents.")),
                         "uncertain")

    def test_quoted_only_reply_requires_review(self):
        self.assertEqual(score(raw("Re: Application received", "> We received your application.")),
                         "uncertain")


if __name__ == "__main__":
    unittest.main()
