"""Base test case that also empties the cache, since the throttles live there."""
from django.core.cache import cache
from django.test import TestCase


class CacheClearingTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        super().setUp()
