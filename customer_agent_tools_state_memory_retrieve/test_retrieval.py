"""Offline tests: SQLite is real; embeddings are synthetic; FAISS tests optional."""
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path
import numpy as np
from pypdf import PdfReader
from config import RAG_PDF_PATH, SQL_DATABASE_PATH
from retrieval.sql import execute_readonly, get_schema, run_sql, parse_sql
from retrieval.rag import normalize, select_results
from scripts.build_sql_database import build


def quiet(*args): pass

class SQLTests(unittest.TestCase):
    def test_count(self):
        self.assertEqual(execute_readonly(SQL_DATABASE_PATH,'SELECT COUNT(*) FROM customers')['rows'], [[100]])
        self.assertEqual(execute_readonly(SQL_DATABASE_PATH,'SELECT COUNT(*) FROM orders')['rows'], [[500]])
    def test_ankara(self):
        self.assertEqual(execute_readonly(SQL_DATABASE_PATH,"SELECT COUNT(*) FROM customers WHERE city='Ankara'")['rows'], [[24]])
    def test_join(self):
        r=execute_readonly(SQL_DATABASE_PATH,'SELECT c.city, COUNT(*) FROM customers c JOIN orders o ON c.id=o.customer_id GROUP BY c.city')
        self.assertEqual(sum(x[1] for x in r['rows']),500)
    def test_cte(self):
        self.assertEqual(execute_readonly(SQL_DATABASE_PATH,'WITH x AS (SELECT * FROM customers) SELECT COUNT(*) FROM x')['rows'], [[100]])
    def test_limit(self):
        r=execute_readonly(SQL_DATABASE_PATH,'SELECT * FROM customers',max_rows=3)
        self.assertEqual(len(r['rows']),3); self.assertTrue(r['truncated'])
    def test_reject(self):
        for q in ['DELETE FROM customers', 'DROP TABLE orders','SELECT 1; DELETE FROM customers',
                  'WITH x AS (SELECT 1) DELETE FROM customers','SELECT * FROM sqlite_master',
                  "SELECT load_extension('x')",'PRAGMA user_version','ATTACH DATABASE \'x\' AS ext',
                  'SELECT * FROM pragma_table_info(\'customers\')']:
            with self.subTest(q=q), self.assertRaises((ValueError,sqlite3.Error)):
                execute_readonly(SQL_DATABASE_PATH,q)
    def test_schema(self):
        schema=get_schema(SQL_DATABASE_PATH); self.assertIn('Ankara',schema); self.assertIn('customer_id',schema)
    def test_fence(self):
        self.assertEqual(parse_sql('```sql\nSELECT 1;\n```'),'SELECT 1;')
    def test_retry(self):
        events=[]; calls=[]
        def generator(q,s,c):
            calls.append(c); return 'SELECT bad_column FROM customers' if not c else 'SELECT COUNT(*) FROM customers'
        result=run_sql('count',SQL_DATABASE_PATH,generator,50,10,1,lambda k,d: events.append(k))
        self.assertEqual(result['rows'],[[100]]); self.assertEqual(len(calls),2); self.assertIn('SQL_REJECTED',events)
    def test_builder_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'demo.sqlite3'; build(path)
            with self.assertRaises(FileExistsError): build(path)
            self.assertEqual(execute_readonly(path,'SELECT COUNT(*) FROM orders')['rows'],[[500]])
    def test_timeout(self):
        with self.assertRaises(sqlite3.Error):
            execute_readonly(SQL_DATABASE_PATH,'SELECT SUM(a.amount*b.amount*c.amount) FROM orders a,orders b,orders c',timeout=.001)

class RAGTests(unittest.TestCase):
    def test_pdf(self):
        pages=PdfReader(RAG_PDF_PATH).pages
        self.assertEqual(len(pages),10); self.assertIn('20 iş günü',pages[2].extract_text()); self.assertIn('2 iş günü uzaktan',' '.join(pages[3].extract_text().split()))
    def test_normalization(self):
        np.testing.assert_allclose(normalize([[3,4],[0,2]]),[[.6,.8],[0,1]],rtol=1e-6)
    def test_zero_vector(self):
        with self.assertRaises(ValueError): normalize([[0,0]])
    def test_threshold(self):
        records=[{'chunk_id':1},{'chunk_id':2},{'chunk_id':3}]
        results=select_results(records,[.9,.7,.69],[0,1,2],.7,quiet)
        self.assertEqual([r['chunk_id'] for r in results],[1,2])
    def test_no_hits(self):
        self.assertEqual(select_results([{'chunk_id':1}],[.2,-1],[0,-1],.7,quiet),[])
    @unittest.skipUnless(importlib.util.find_spec('faiss'), 'FAISS not installed')
    def test_faiss(self):
        import faiss
        index=faiss.IndexFlatIP(2); index.add(normalize([[1,0],[0,1],[-1,0]]))
        scores,ids=index.search(normalize([[1,0]]),3)
        self.assertEqual([r['chunk_id'] for r in select_results([{'chunk_id':i} for i in range(3)],scores[0],ids[0],.7,quiet)],[0])

if __name__=='__main__': unittest.main(verbosity=2)
