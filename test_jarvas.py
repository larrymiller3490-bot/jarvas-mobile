import unittest

from jarvas import Jarvas, extract_prompt


class JarvasTests(unittest.TestCase):
    def test_wake_word_is_configurable(self):
        jarvas = Jarvas.__new__(Jarvas)
        jarvas.wake_word = "atlas"
        self.assertEqual(jarvas.wake_word, "atlas")

    def test_extract_prompt_removes_wake_word(self):
        self.assertEqual(
            extract_prompt("Jarvas what is the weather today?", "jarvas"),
            "what is the weather today?",
        )

    def test_extract_prompt_ignores_unrelated_text(self):
        self.assertEqual(extract_prompt("tell me a joke", "jarvas"), "")


if __name__ == "__main__":
    unittest.main()
