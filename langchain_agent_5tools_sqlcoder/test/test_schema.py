import unittest
from pathlib import Path
from pydantic import ValidationError
from schema.models import AgentInput, EmptyInput, FAQList, SearchInput, SearchOutput


class SchemaTests(unittest.TestCase):
    def test_valid_faq(self):
        path = Path(__file__).resolve().parents[1] / 'input.json'
        pairs = FAQList.validate_json(path.read_text(encoding='utf-8'))
        self.assertEqual(len(pairs), 5)

    def test_invalid_faq(self):
        with self.assertRaises(ValidationError):
            FAQList.validate_json('[{"question":"İade?"}]')

    def test_empty_question(self):
        with self.assertRaises(ValidationError):
            AgentInput(question='   ')

    def test_wrong_query_type(self):
        with self.assertRaises(ValidationError):
            SearchInput(query=123)

    def test_extra_argument(self):
        with self.assertRaises(ValidationError):
            EmptyInput.model_validate({'name': 'test'})

    def test_valid_search_output(self):
        result = SearchOutput.model_validate_json(
            '{"query":"LangChain","results":[{"title":"Docs","link":"https://example.com","snippet":""}]}')
        self.assertEqual(len(result.results), 1)


if __name__ == '__main__':
    unittest.main()
