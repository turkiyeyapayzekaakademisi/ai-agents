import unittest
from unittest.mock import patch, Mock
from agent.tool_events import tool_event_scope
from knowledge.sql_generator import generate_sql, parse_sql
from agent.monitor import StateMonitor
from knowledge.customer_db import execute_readonly
from config import CUSTOMER_DB

class SQLCoderTests(unittest.TestCase):
    def test_completion_and_events(self):
        response = Mock(ok=True)
        response.json.return_value = {'response': 'SELECT COUNT(*) FROM customers;', 'eval_count': 9, 'done_reason': 'stop'}
        events = []
        with patch('knowledge.sql_generator.requests.post', return_value=response) as post:
            with tool_event_scope(events.append, {'id': 'sql-1', 'name': 'text_to_sql_tool'}):
                query = generate_sql('How many customers?', 'CREATE TABLE customers (customer_id INTEGER);', 'http://localhost:11434')
        self.assertEqual(execute_readonly(CUSTOMER_DB, query)['rows'], [[8]])
        body = post.call_args.kwargs['json']
        self.assertEqual(body['model'], 'sqlcoder:7b')
        self.assertTrue(body['raw'])
        self.assertNotIn('format', body)
        self.assertIn('SQLite', body['prompt'])
        self.assertEqual([e['phase'] for e in events], ['START','END'])
        self.assertEqual(events[0]['id'], 'sql-1')
        monitor = StateMonitor('test', enabled=False)
        monitor.tool_start('sql-1', 'text_to_sql_tool', {})
        for event in events: monitor.event(event)
        self.assertEqual(monitor.state.sql_model_calls, 1)
        self.assertEqual(monitor.state.tool_calls, 1)
        self.assertEqual(monitor.state.tool_substeps, 1)

    def test_sql_parsing(self):
        self.assertEqual(parse_sql('```sql\nSELECT 1;\n```'), 'SELECT 1;')
        for invalid in ['', 'I do not know', 'DROP TABLE customers', 'Here is the SQL: SELECT 1']:
            with self.assertRaises(ValueError): parse_sql(invalid)
        with self.assertRaises(ValueError): generate_sql('test', '', 'http://localhost:11434', 'qwen3:4b')

    def test_rag_events_and_reset(self):
        monitor = StateMonitor('test', enabled=False)
        monitor.tool_start('rag-1', 'hr_rag_tool', {'query':'izin'})
        with tool_event_scope(monitor.event, {'id':'rag-1', 'name':'hr_rag_tool'}):
            from agent.tool_events import emit
            emit('QUERY_EMBEDDING','START',query='izin')
            emit('QUERY_EMBEDDING','END',dimension=2,vector=[0.5,0.5])
            emit('FAISS_SEARCH','START',top_k=3)
            emit('FAISS_SEARCH','END',chunks=[{}, {}, {}])
        self.assertEqual(monitor.state.rag_retrieval_calls, 1)
        self.assertEqual(monitor.state.rag_chunks_retrieved, 3)
        self.assertEqual(monitor.state.tool_substeps, 2)
        self.assertEqual(monitor.state.tool_details[1]['data']['vector'], [0.5,0.5])
        self.assertEqual(StateMonitor('new',enabled=False).state.tool_details, [])

if __name__ == '__main__': unittest.main()
