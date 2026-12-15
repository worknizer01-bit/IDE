import unittest

from modules.credential_scanner import scan_text, sanitize_text, find_candidates


class CredentialScannerTests(unittest.TestCase):
    def test_password_assignment_redacts_only_value(self):
        cleaned, categories = sanitize_text("Password: ExampleSecret123!")
        self.assertIn("password", categories)
        self.assertEqual(cleaned, "Password: [REDACTED]")

    def test_credential_abbreviation(self):
        self.assertIn("credential", scan_text("cred.: example-user / example-pass"))

    def test_secret_label(self):
        self.assertTrue(scan_text("secret = SyntheticSecret123!"))

    def test_fuzzy_misspelled_label_is_reviewed(self):
        categories = scan_text("passwrod: SyntheticSecret123!")
        self.assertIn("fuzzy_credential_label_review", categories)

    def test_complex_unlabelled_string_is_reviewed(self):
        categories = scan_text("Possible value: Qx7!mN2@pL9#vR4$")
        self.assertIn("complex_secret_candidate_review", categories)

    def test_candidate_value_and_exact_offsets(self):
        text = "Open settings. Password: SyntheticSecret123! then continue."
        candidates = find_candidates(text)
        self.assertTrue(any(item["candidate"] == "SyntheticSecret123!" for item in candidates))
        item = next(item for item in candidates if item["candidate"] == "SyntheticSecret123!")
        self.assertEqual(text[item["start"]:item["end"]], "SyntheticSecret123!")

    def test_normal_procedure_text_not_flagged(self):
        self.assertEqual(scan_text("Open Control Panel and select Programs."), [])

    def test_known_private_key_header_flagged(self):
        self.assertIn("private_key_header", scan_text("-----BEGIN PRIVATE KEY-----"))


if __name__ == "__main__":
    unittest.main()
