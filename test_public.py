"""Legacy searches and focused public reproductions of observed failures."""

import unittest

from search import search


class HistoricalSearchTests(unittest.TestCase):
    def test_single_term_counts_distinct_values_and_positions(self):
        segments = [(1, [
            (7, {"f": [[["p"], ["p"]], [["p"]]]}),
            (4, {"f": [[["p"]]]}),
            (1, {"f": [[["P"]]]}),
        ])]
        queries = [
            (["f"], [["p"]], 0, 3),
            (["f"], [["p"]], 0, 1),
            (["f"], [["missing"]], 0, 10),
        ]
        self.assertEqual(search(segments, queries), [
            [(7, 3, 0), (4, 1, 0)], [(7, 3, 0)], [],
        ])

    def test_adjacent_and_one_gap(self):
        segments = [(2, [
            (1, {"t": [[["a"], ["b"], ["a"], [], ["b"]]]}),
            (8, {"t": [[["b"], ["a"]]]}),
        ])]
        queries = [
            (["t"], [["a"], ["b"]], 0, 9),
            (["t"], [["a"], ["b"]], 1, 9),
        ]
        self.assertEqual(search(segments, queries), [[(1, 1, 0)], [(1, 2, 0)]])

    def test_never_join_fields_or_values(self):
        segments = [(1, [
            (1, {"title": [[["a"]]], "body": [[[], ["b"]]]}),
            (2, {"title": [[["a"]], [[], ["b"]]]}),
            (3, {"body": [[["a"], ["b"]]]}),
        ])]
        queries = [(["title", "body"], [["a"], ["b"]], 100, 10)]
        self.assertEqual(search(segments, queries), [[(3, 1, 0)]])


class MergeAndPhraseTests(unittest.TestCase):
    def test_newer_segment_replaces_whole_document_and_deletes(self):
        segments = [
            (9, [(17, {"body": [[["暖灯"]]]}), (21, None)]),
            (3, [
                (17, {"title": [[["蓝色"], ["灯"]]]}),
                (21, {"title": [[["灯"]]]}),
            ]),
        ]
        queries = [
            (["title"], [["蓝色"], ["灯"]], 0, 5),
            (["title"], [["灯"]], 0, 5),
            (["body"], [["暖灯"]], 0, 5),
        ]
        self.assertEqual(search(segments, queries), [[], [], [(17, 1, 0)]])

    def test_synonym_occurrence_is_a_position_not_a_count_of_terms(self):
        segments = [(1, [(8, {"title": [[["蓝", "蓝色", "蓝"], ["灯"]]]})])]
        queries = [(["title"], [["蓝色", "蓝", "蓝"], ["灯"]], 0, 9)]
        self.assertEqual(search(segments, queries), [[(8, 1, 0)]])

    def test_repeated_term_requires_distinct_positions(self):
        segments = [(1, [(5, {"f": [[["a"], ["a"], ["a"]]]})])]
        queries = [(["f"], [["a"], ["a"]], 0, 9)]
        self.assertEqual(search(segments, queries), [[(5, 2, 0)]])

    def test_gap_budget_applies_to_the_entire_phrase(self):
        segments = [(1, [(9, {"f": [[["a"], [], ["b"], [], ["c"]]]})])]
        phrase = [["a"], ["b"], ["c"]]
        queries = [(["f"], phrase, 1, 3), (["f"], phrase, 2, 3)]
        self.assertEqual(search(segments, queries), [[], [(9, 1, 2)]])


if __name__ == "__main__":
    unittest.main()
