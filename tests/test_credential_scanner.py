import unittest

from modules.credential_scanner import scan_text, sanitize_text, find_candidates


class CredentialScannerTests(unittest.TestCase):
    def test_password_assignment_redacts_only_value(self):
        cleaned, categories = sanitize_text("Password: ExampleSecret123!")
        self.assertIn("password", categories)
        self.assertEqual(cleaned, "Password: [REDACTED]")

    def test_secret_label(self):
        self.assertTrue(scan_text("secret = SyntheticSecret123!"))

    def test_otp_numeric_value(self):
        cleaned, categories = sanitize_text("OTP: 583921")
        self.assertIn("pin", categories)
        self.assertEqual(cleaned, "OTP: [REDACTED]")

    def test_candidate_offsets(self):
        source = "Open settings. Password: SyntheticSecret123! then continue."
        item = next(x for x in find_candidates(source) if x["candidate"] == "SyntheticSecret123!")
        self.assertEqual(source[item["start"]:item["end"]], item["candidate"])

    def test_procedure_phrases_are_not_flagged(self):
        examples = [
            "View OTP", "Reset request:", "Password reset request",
            "Employee ID number", "The application will ask you for an OTP Code",
            "The password has been reset for the users below",
            "Vulnerability (CVE-2024-22394) in SonicWall SonicOS",
            "Stored in Google Chrome.", "at least every 60 days",
            "Files from Endpoints-GRA",\n            "Reset Tool", "Vulnerability (CVE-2023-21719) in Windows", "Reset Assistance",
            "using their email but must know the current password.",
            "Reset must be requested from the direct manager of the user.",
            "and/or intellectual property laws",
        ]
        for source in examples:
            with self.subTest(source=source):
                self.assertEqual(scan_text(source), [])
                self.assertEqual(sanitize_text(source)[0], source)

    def test_known_tokens_are_detected(self):
        self.assertIn("aws_access_key", scan_text("AKIA1234567890ABCDEF"))

    def test_private_key_header_is_detected(self):
        self.assertIn("private_key_header", scan_text("-----BEGIN PRIVATE KEY-----"))


if __name__ == "__main__":
    unittest.main()
