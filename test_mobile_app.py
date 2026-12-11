import os
import unittest
from unittest.mock import Mock

from app_server import create_app


class MobileAppTests(unittest.TestCase):
    def setUp(self):
        self.environment = {
            "OPENAI_API_KEY": "test-key",
            "JARVAS_ACCESS_CODE": "test-access",
            "JARVAS_SESSION_SECRET": "test-session-secret",
        }
        self.previous = {key: os.environ.get(key) for key in self.environment}
        os.environ.update(self.environment)
        self.client_mock = Mock()
        self.app = create_app(openai_client=self.client_mock)
        self.app.config.update(TESTING=True)
        self.web = self.app.test_client()

    def tearDown(self):
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_chat_requires_login(self):
        response = self.web.post("/api/chat", json={"message": "Hello"})
        self.assertEqual(response.status_code, 401)

    def test_login_rejects_wrong_access_code(self):
        response = self.web.post("/api/login", json={"code": "wrong"})
        self.assertEqual(response.status_code, 401)

    def test_chat_returns_ai_reply_after_login(self):
        completion = Mock()
        completion.choices = [Mock(message=Mock(content="Hello there."))]
        self.client_mock.chat.completions.create.return_value = completion
        self.web.post("/api/login", json={"code": "test-access"})
        response = self.web.post("/api/chat", json={"message": "Hello"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"reply": "Hello there."})


if __name__ == "__main__":
    unittest.main()
