import unittest

from suggest_fix import _ground_code, parse_response


class SuggestFixTests(unittest.TestCase):
    def test_exact_source_evidence_keeps_code(self):
        response = """[ANALYSE]
The issue is visible on the cited line.
[PREUVE]
4: run(user_input)
[CORRECTION]
Validate the input before running it.
[CODE À COPIER]
if (!user_input) return;
[VALIDATION]
Run the relevant tests.
"""
        result = _ground_code(parse_response(response), "3: const user_input = input;\n4: run(user_input)")

        self.assertEqual(result["code"], "if (!user_input) return;")
        self.assertEqual(result["evidence"], "4: run(user_input)")
        self.assertNotIn("reliabilityWarning", result)

    def test_code_is_hidden_when_evidence_is_not_in_context(self):
        response = """{
          "analysis": "The input is unsafe.",
          "evidence": "4: sanitize(input)",
          "proposedFix": "Validate the input.",
          "code": "sanitize(input)",
          "validation": "Run the tests."
        }"""
        result = _ground_code(parse_response(response), "4: run(input)")

        self.assertEqual(result["code"], "")
        self.assertEqual(result["evidence"], "")
        self.assertIn("reliabilityWarning", result)

    def test_heading_inside_code_fence_does_not_split_response(self):
        response = """[ANALYSE]
The source contains a marker.
[PREUVE]
2: const marker = "[VALIDATION]";
[CORRECTION]
Replace the marked line.
[CODE À COPIER]
```js
const marker = "[VALIDATION]";
```
[VALIDATION]
Run the relevant tests.
"""
        result = parse_response(response)

        self.assertEqual(result["code"], 'const marker = "[VALIDATION]";')
        self.assertEqual(result["validation"], "Run the relevant tests.")


if __name__ == "__main__":
    unittest.main()
