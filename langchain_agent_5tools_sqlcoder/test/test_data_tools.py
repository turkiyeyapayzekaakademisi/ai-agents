"""Yerel veri ve güvenlik testleri. Gerçek LLM veya API gerekmez."""
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path
from config import HR_SOURCE
from knowledge.customer_db import create_database, database_schema, execute_readonly
from knowledge.hr_store import read_chunks, build_index, retrieve
from schema.retrieval import HRInput, SQLInput, HRResult

class DataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'customers.sqlite3'
        create_database(self.path)

    def test_counts(self):
        for table, count in [('customers', 8), ('products', 5), ('orders', 12)]:
            self.assertEqual(execute_readonly(self.path, f'SELECT COUNT(*) FROM {table}')['rows'], [[count]])

    def test_city(self):
        self.assertEqual(execute_readonly(self.path, "SELECT count(*) FROM customers WHERE city='Ankara'")['rows'], [[3]])

    def test_join_aggregate(self):
        result = execute_readonly(self.path, "SELECT c.name, SUM(o.quantity * o.unit_price_tl) AS total FROM customers c JOIN orders o ON c.customer_id=o.customer_id WHERE o.status='completed' GROUP BY c.customer_id ORDER BY total DESC LIMIT 1")
        self.assertEqual(result['rows'], [['Deniz Akın', 52000]])

    def test_unsafe_queries(self):
        for sql in ['DELETE FROM customers','DROP TABLE orders','ATTACH DATABASE \'other.db\' AS other','PRAGMA table_info(customers)', 'SELECT * FROM sqlite_master', "SELECT load_extension('x')", 'SELECT 1; DELETE FROM customers', 'WITH x AS (SELECT 1) DELETE FROM customers']:
            with self.subTest(sql=sql), self.assertRaises((sqlite3.Error, ValueError)):
                execute_readonly(self.path, sql)
        self.assertEqual(execute_readonly(self.path, 'SELECT count(*) FROM customers')['rows'], [[8]])

    def test_limit(self):
        result = execute_readonly(self.path, 'SELECT * FROM orders', max_rows=3)
        self.assertEqual(len(result['rows']), 3)
        self.assertTrue(result['truncated'])

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError): create_database(self.path)

    def test_schema(self):
        self.assertIn('unit_price_tl', database_schema(self.path))

    def test_chunks(self):
        chunks = read_chunks(HR_SOURCE)
        self.assertEqual(len(chunks), 10)
        self.assertEqual(len({c['chunk_id'] for c in chunks}), 10)
        self.assertIn('2 gün', chunks[1]['text'])

    def test_input_validation(self):
        for cls, data in [(HRInput, {'query':''}), (SQLInput, {'question':123}), (SQLInput, {'question':'soru','sql':'SELECT 1'})]:
            with self.assertRaises(ValueError): cls.model_validate(data)

    @unittest.skipUnless(importlib.util.find_spec('faiss'), 'FAISS kurulu değil')
    def test_rag_top_three(self):
        class FakeEmbeddings:
            def embed_documents(self, texts):
                return [[1., float(i+1)] for i, _ in enumerate(texts)]
            def embed_query(self, query): return [1., 2.]
        directory = Path(self.tmp.name) / 'vdb'
        model = FakeEmbeddings()
        build_index(HR_SOURCE, directory, model, 'fake')
        chunks = retrieve('remote work', directory, model, 'fake')
        self.assertEqual(chunks[0]['chunk_id'], 'HR-02')
        self.assertEqual(len(HRResult(query='remote work', chunks=chunks).chunks), 3)

if __name__ == '__main__': unittest.main()
