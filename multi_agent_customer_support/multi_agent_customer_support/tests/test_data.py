import json
import unittest
from tools.json_reader import read_faq
from mcp_server.filesystem import read_allowed_file


class DataTests(unittest.TestCase):
    def check_faq(self, result):
        data = json.loads(result)
        self.assertEqual(data['dataset'], 'demo')
        self.assertEqual(len(data['faqs']), 5)
        for item in data['faqs']:
            self.assertTrue(item['question'] and item['answer'])

    def test_mobile(self): self.check_faq(read_faq('mobile_faq.json'))
    def test_web(self): self.check_faq(read_faq('web_faq.json'))
    def test_membership(self): self.check_faq(read_allowed_file('non_technical_faq.json'))
    def test_billing(self): self.check_faq(read_allowed_file('billing_faq.json'))
    def test_local_rejects_non_technical(self):
        with self.assertRaises(ValueError): read_faq('non_technical_faq.json')
    def test_mcp_rejects_traversal(self):
        with self.assertRaises(ValueError): read_allowed_file('../mobile_faq.json')
    def test_mcp_rejects_absolute(self):
        with self.assertRaises(ValueError): read_allowed_file('/etc/passwd')
    def test_mcp_rejects_unknown(self):
        with self.assertRaises(ValueError): read_allowed_file('unknown.json')
