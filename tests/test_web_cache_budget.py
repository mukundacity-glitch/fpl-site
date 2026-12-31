import unittest
from unittest.mock import patch
import vortex_web as web

class WebResponseCacheBudgetTests(unittest.TestCase):
    def setUp(self):
        web.clear_api_cache()
        self.addCleanup(web.clear_api_cache)
        self.clock = 100.0
        self.stamp = (1, 1)
        p = patch.object(web.time, "monotonic", side_effect=lambda: self.clock)
        q = patch.object(web, "_feed_stamp", side_effect=lambda: self.stamp)
        b = patch.object(web, "_API_CACHE_MAX_BYTES", 20)
        n = patch.object(web, "_API_CACHE_MAX_ENTRIES", 3)
        for item in (p,q,b,n):
            item.start()
            self.addCleanup(item.stop)

    def put(self, key, raw=b"a"*5, compressed=b"b"*3, ttl=10):
        web._api_cache_put(key,ttl,raw,compressed,"application/json","private, max-age=5")

    def test_payload_limit_accounts_for_both_serializations_and_lru(self):
        self.put("a")
        self.put("b")
        self.assertIsNotNone(web._api_cache_get("a"))
        self.put("c")
        self.assertIsNone(web._api_cache_get("b"))
        self.assertEqual(web._api_cache_get("a")[:2],(b"a"*5,b"b"*3))
        self.assertEqual(web._api_cache_get("c")[:2],(b"a"*5,b"b"*3))
        self.assertLessEqual(sum(web._api_cache_size(x) for x in web._api_cache.values()),20)

    def test_expiry_and_feed_change_remove_entries(self):
        self.put("a",ttl=1)
        self.put("b")
        self.clock+=2
        self.assertIsNone(web._api_cache_get("a"))
        self.assertNotIn("a",web._api_cache)
        self.stamp=(2,1)
        self.assertIsNone(web._api_cache_get("b"))
        self.assertFalse(web._api_cache)

    def test_oversized_response_is_not_retained(self):
        self.put("a",raw=b"x"*21,compressed=None)
        self.assertIsNone(web._api_cache_get("a"))
        self.assertFalse(web._api_cache)

    def test_entry_limit_replacement_and_global_clear(self):
        for key in "abcd": self.put(key,raw=b"x",compressed=None)
        self.assertEqual(list(web._api_cache),"b c d".split())
        self.put("d",raw=b"changed",compressed=None)
        self.assertEqual(web._api_cache_get("d")[0],b"changed")
        web.clear_api_cache()
        self.assertFalse(web._api_cache)
