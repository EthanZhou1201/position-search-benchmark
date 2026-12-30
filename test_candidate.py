"""Regressions for document liveness, positional chains and ranking."""

from copy import deepcopy
import unittest

from search import search


class VersionTests(unittest.TestCase):
    def test_deletion_in_an_otherwise_empty_segment(self):
        segments = [
            (2, [(8, None)]),
            (1, [(8, {"f": [[["x"], ["y"]]]}), (9, {"f": [[["x"]]]})]),
        ]
        queries = [(["f"], [["x"]], 0, 9), (["f"], [["x"], ["y"]], 0, 9)]
        self.assertEqual(search(segments, queries), [[(9, 1, 0)], []])

    def test_recreation_and_last_record_of_same_segment(self):
        old = {"t": [[["a"], ["b"]]]}
        new = {"t": [[["c"]]]}
        segments = [
            (31, [(1, new), (2, new), (2, None), (3, None), (3, new)]),
            (8, [(1, old), (2, old), (3, old), (4, old)]),
            (22, [(1, None), (4, {})]),
        ]
        queries = [(["t"], [["a"]], 0, 10), (["t"], [["c"]], 0, 10)]
        self.assertEqual(search(segments, queries), [[], [(1, 1, 0), (3, 1, 0)]])

    def test_cannot_join_terms_from_different_generations(self):
        segments = [
            (1, [(7, {"f": [[["old"], ["other"]]]})]),
            (2, [(7, {"f": [[["other"], ["new"]]]})]),
        ]
        queries = [
            (["f"], [["old"], ["new"]], 0, 10),
            (["f"], [["other"], ["new"]], 0, 10),
        ]
        self.assertEqual(search(segments, queries), [[], [(7, 1, 0)]])


class ChainTests(unittest.TestCase):
    def test_earliest_end_shared_across_starts_and_multiple_paths(self):
        value = [["a"], ["a"], ["b"], ["b"], ["c"], ["c"]]
        segments = [(1, [(6, {"f": [value]})])]
        phrase = [["a"], ["b"], ["c"]]
        queries = [(["f"], phrase, budget, 3) for budget in (0, 1, 2, 9)]
        self.assertEqual(search(segments, queries), [
            [], [(6, 1, 1)], [(6, 2, 1)], [(6, 2, 1)],
        ])

    def test_same_position_may_match_two_slots_but_not_both_in_one_chain(self):
        value = [["a", "b", "a"], [], ["a", "b"], ["b"]]
        segments = [(1, [(4, {"t": [value]})])]
        phrase = [["a", "b", "a"], ["b", "a"]]
        queries = [
            (["t", "t"], phrase, 0, 10),
            (["t"], phrase, 1, 10),
            (["t"], [["a"], ["b"], ["b"]], 1, 10),
        ]
        self.assertEqual(search(segments, queries), [
            [(4, 1, 0)], [(4, 2, 0)], [(4, 1, 1)],
        ])

    def test_empty_slots_in_data_and_disjoint_value_boundaries(self):
        fields = {
            "f": [[], [["a"]], [[], ["b"]], [["a"], [], [], ["b"]]],
            "g": [[["a"]], [[], ["b"]]],
            "empty": [],
        }
        segments = [(1, [(5, fields)])]
        phrase = [["a"], ["b"]]
        queries = [(["g", "f", "empty"], phrase, gap, 10) for gap in (1, 2, 100)]
        self.assertEqual(search(segments, queries), [[], [(5, 1, 2)], [(5, 1, 2)]])

    def test_many_overlapping_occurrences_of_a_repeated_word(self):
        n, k = 4096, 16
        segments = [(1, [(42, {"t": [[["u"]] * n]})])]
        queries = [(["t"], [["u"]] * k, 0, 1)]
        self.assertEqual(search(segments, queries), [[(42, n - k + 1, 0)]])


class ResultTests(unittest.TestCase):
    def test_aggregate_then_order_by_hits_gap_and_numeric_id_before_limit(self):
        adjacent = [["a"], ["b"]]
        separated = [["a"], [], [], ["b"]]
        segments = [(1, [
            (1, {"f": [separated]}),
            (12, {"f": [adjacent]}),
            (4, {"f": [adjacent]}),
            (30, {"f": [separated], "g": [separated]}),
        ])]
        queries = [
            (["f", "g", "f"], [["a"], ["b"]], 2, limit)
            for limit in (0, 2, 10)
        ]
        self.assertEqual(search(segments, queries), [
            [], [(30, 2, 2), (4, 1, 0)],
            [(30, 2, 2), (4, 1, 0), (12, 1, 0), (1, 1, 2)],
        ])

    def test_identical_values_and_reused_queries_do_not_mutate_the_input(self):
        value = [["red", "red", "Red"]]
        segments = [(9, []), (7, [(2, {"t": [value, value]})])]
        query = (["t", "t"], [["red", "Red", "red"]], 0, 3)
        queries = [query, (["T"], [["red"]], 0, 2), query]
        before = deepcopy((segments, queries))
        expected = [[(2, 2, 0)], [], [(2, 2, 0)]]
        self.assertEqual(search(segments, queries), expected)
        self.assertEqual((segments, queries), before)
        self.assertEqual(search([], queries), [[], [], []])
        self.assertEqual(search(segments, []), [])


if __name__ == "__main__":
    unittest.main()
