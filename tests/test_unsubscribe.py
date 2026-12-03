import os
import unittest
from unittest.mock import patch

import app as app_module
from send_newsletter import build_message
from unsubscribe import create_unsubscribe_token, create_unsubscribe_url


class FakeConnection:
    def __init__(self):
        self.deleted_ids = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=()):
        if query.startswith("DELETE FROM subscribers"):
            self.deleted_ids.append(params[0])


class UnsubscribeTests(unittest.TestCase):
    def setUp(self):
        self.previous_db_initialized = app_module.db_initialized
        app_module.db_initialized = True
        self.connection = FakeConnection()
        self.client = app_module.app.test_client()

    def tearDown(self):
        app_module.db_initialized = self.previous_db_initialized

    def test_get_confirms_intent_without_deleting_subscriber(self):
        with patch.dict(os.environ, {"NEWSLETTER_UNSUBSCRIBE_SECRET": "test-secret"}), patch.object(
            app_module, "get_db_connection", return_value=self.connection
        ):
            token = create_unsubscribe_token(42)
            response = self.client.get(f"/unsubscribe/{token}")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Confirma que n\xc3\xa3o quer mais receber", response.data)
        self.assertEqual(self.connection.deleted_ids, [])

    def test_post_deletes_subscriber_for_valid_token(self):
        with patch.dict(os.environ, {"NEWSLETTER_UNSUBSCRIBE_SECRET": "test-secret"}), patch.object(
            app_module, "get_db_connection", return_value=self.connection
        ):
            token = create_unsubscribe_token(42)
            response = self.client.post(f"/unsubscribe/{token}")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Descadastro confirmado", response.data)
        self.assertEqual(self.connection.deleted_ids, [42])

    def test_invalid_token_does_not_delete_subscriber(self):
        with patch.dict(os.environ, {"NEWSLETTER_UNSUBSCRIBE_SECRET": "test-secret"}), patch.object(
            app_module, "get_db_connection", return_value=self.connection
        ):
            response = self.client.post("/unsubscribe/not-a-valid-token")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.connection.deleted_ids, [])

    def test_missing_secret_returns_service_unavailable(self):
        with patch.dict(os.environ, {"NEWSLETTER_UNSUBSCRIBE_SECRET": ""}):
            response = self.client.get("/unsubscribe/any-token")

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Descadastro temporariamente indispon\xc3\xadvel", response.data)

    def test_unsubscribe_url_requires_https(self):
        with patch.dict(os.environ, {"NEWSLETTER_UNSUBSCRIBE_SECRET": "test-secret"}):
            with self.assertRaises(ValueError):
                create_unsubscribe_url("http://example.com", 42)

    def test_message_personalizes_unsubscribe_link_in_html_and_plain_text(self):
        subscriber = {
            "id": 42,
            "first_name": "Ana",
            "last_name": "Silva",
            "email": "ana@example.com",
        }
        url = "https://example.com/unsubscribe/signed-token"
        message = build_message(
            "sender@example.com",
            subscriber,
            "Market Brief",
            "Olá, {{first_name}}!",
            '<p>Olá, {{first_name}}!</p><a href="{{unsubscribe_url}}">Cancelar inscrição</a>',
            url,
        )
        plain, html = message.get_payload()

        self.assertIn("Olá, Ana!", plain.get_content())
        self.assertIn(url, plain.get_content())
        self.assertIn("Olá, Ana!", html.get_content())
        self.assertIn(url, html.get_content())
        self.assertNotIn("{{unsubscribe_url}}", html.get_content())


if __name__ == "__main__":
    unittest.main()
