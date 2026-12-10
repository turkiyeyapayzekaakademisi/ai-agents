"""Bağımlılık gerektirmeyen deterministik testler. python -m unittest test_policy -v"""
import unittest
from authentication import identify, authorize, allowed_tools, token_digest, read_json, USERS_PATH, PERMISSIONS_PATH
from guards import decision, windows

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.users, self.permissions = read_json(USERS_PATH), read_json(PERMISSIONS_PATH)
        self.hashes = {'user1': token_digest('test-one'), 'user2': token_digest('test-two')}
    def test_identity(self):
        self.assertEqual(identify('test-one', self.hashes), 'user1')
        self.assertEqual(identify('test-two', self.hashes), 'user2')
        self.assertIsNone(identify('user1', self.hashes))
        self.assertIsNone(identify('', self.hashes))
    def test_permissions(self):
        for tool in ('technical_support_tool','non_technical_support_tool'):
            self.assertTrue(authorize('user1', tool, self.users, self.permissions))
            self.assertFalse(authorize('user2', tool, self.users, self.permissions))
            self.assertFalse(authorize('unknown', tool, self.users, self.permissions))
        self.assertEqual(allowed_tools('user2', self.users, self.permissions), set())
        self.assertFalse(authorize('user1','unknown_tool', self.users, self.permissions))
    def test_input_guard(self):
        limits = {'meta_malicious': .5}
        self.assertEqual(decision({'meta_malicious': .2}, limits), 'ALLOW')
        self.assertEqual(decision({'meta_malicious': .5}, limits), 'BLOCK')
        self.assertEqual(decision({'meta_malicious': .8}, limits), 'BLOCK')
        with self.assertRaises(ValueError): decision({}, limits)
        with self.assertRaises(ValueError): decision({'meta_malicious': float('nan')}, limits)
    def test_topic(self):
        self.assertEqual(decision({'politics': .71},{'politics': .7}),'BLOCK')
        self.assertEqual(decision({'politics': .69},{'politics': .7}),'ALLOW')
    def test_windows_cover_all(self):
        ids=list(range(1000)); parts=windows(ids)
        self.assertEqual(set().union(*(set(w) for w in parts)),set(ids))
        self.assertEqual(parts[0][-64:], parts[1][:64])
        self.assertEqual(windows([1]), [[1]])
        with self.assertRaises(ValueError): windows([])
        with self.assertRaises(ValueError): windows(list(range(50000)))

if __name__ == '__main__': unittest.main(verbosity=2)
