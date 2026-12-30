"""Regression traces for version selection, position chains and top-k ranking."""

from copy import deepcopy
import unittest

from search import search


class VersionTests(unittest.TestCase):
    def test_highest_segment_and_last_record_win_even_when_empty(self):
        old = {"t": [[["old"]]]}
        new = {"t": [[["new"]]]}
        segments = [
            (30, [(1, old), (1, None), (2, new), (2, {}), (3, None), (3, new)]),
            (7, [(1, old), (2, old), (3, old), (4, old)]),
            (10, [(4, None)]),
        ]
        queries = [(["t"], [["old"]], 0, 10), (["t"], [["new"]], 0, 10)]
        self.assertEqual(search(segments, queries), [[], [(3, 1, 0)]])

    def test_recreation_cannot_inherit_missing_field_from_pre_delete_version(self):
        segments = [
            (11, [(7, {"body": [[["kept"]]], "title": []})]),
            (3, [(7, {"title": [[["gone"]]], "tags": [[["gone"]]]})]),
            (5, [(7, None)]),
        ]
        queries = [(["title", "tags"], [["gone"]], 9, 1),
                   (["body"], [["kept"]], 0, 1)]
        self.assertEqual(search(segments, queries), [[], [(7, 1, 0)]])


class PositionTests(unittest.TestCase):
    def test_two_starts_share_the_same_earliest_end(self):
        # Both starts can reach c at 4 via either b. Their gaps are 2 and 1.
        segments = [(1, [(3, {"f": [[["a"], ["a"], ["b"], ["b"], ["c"], ["c"]]]})])]
        phrase = [["a"], ["b"], ["c"]]
        queries = [(["f"], phrase, budget, 10) for budget in range(3)]
        self.assertEqual(search(segments, queries), [[], [(3, 1, 1)], [(3, 2, 1)]])

    def test_alternatives_on_one_position_cannot_fill_two_slots(self):
        segments = [(1, [
            (1, {"f": [[["A", "a", "A"]]]}),
            (2, {"f": [[["A", "a"], [], ["a", "A"]]]}),
        ])]
        duplicate = ["a", "A", "a"]
        queries = [(["f", "f"], [duplicate, duplicate], 1, 10),
                   (["f"], [duplicate], 0, 10)]
        self.assertEqual(search(segments, queries), [[(2, 1, 1)], [(2, 2, 0), (1, 1, 0)]])

    def test_values_and_fields_are_independent_even_at_huge_slop(self):
        pair = [["p"], [], ["q"]]
        segments = [(1, [
            (2, {"a": [[], pair, pair], "b": [[["p"]], [[], ["q"]]], "c": [pair]}),
            (7, {"a": [[["p"]]], "b": [[[], [], ["q"]]]}),
        ])]
        query = (["a", "b", "a", "c", "missing"], [["p"], ["q"]], 10**9, 5)
        self.assertEqual(search(segments, [query]), [[(2, 3, 1)]])

    def test_only_complete_suffixes_count_in_a_long_repeated_run(self):
        segments = [(1, [(9, {"x": [[["x"]] * 4096]})])]
        query = (["x"], [["x"]] * 16, 0, 3)
        self.assertEqual(search(segments, [query]), [[(9, 4081, 0)]])


class RankingTests(unittest.TestCase):
    def test_rank_by_hits_then_gap_then_numeric_id_before_limit(self):
        near = [["a"], ["b"]]
        far = [["a"], [], [], ["b"]]
        segments = [(1, [
            (1, {"f": [far]}), (17, {"f": [near]}), (9, {"f": [near]}),
            (80, {"f": [far], "g": [far]}),
        ])]
        phrase = [["a"], ["b"]]
        queries = [(["f", "g"], phrase, 2, limit) for limit in (0, 2, 10)]
        self.assertEqual(search(segments, queries), [
            [], [(80, 2, 2), (9, 1, 0)],
            [(80, 2, 2), (9, 1, 0), (17, 1, 0), (1, 1, 2)],
        ])

    def test_repeated_queries_and_calls_preserve_inputs_and_best_gap(self):
        segments = [(3, [(4, {"F": [[["x"], [], ["y"], ["x"], ["y"]]]})])]
        query = (["F", "f"], [["x", "x"], ["y"]], 1, 10)
        queries = [query, query]
        before = deepcopy((segments, queries))
        self.assertEqual(search(segments, []), [])
        self.assertEqual(search([], queries), [[], []])
        for _ in range(2):
            self.assertEqual(search(segments, queries), [[(4, 2, 0)], [(4, 2, 0)]])
            self.assertEqual((segments, queries), before)
