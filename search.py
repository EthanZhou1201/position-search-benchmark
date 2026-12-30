"""In-memory segment merger and positional phrase retrieval."""

from bisect import bisect_right


def _index_document(index, docid, fields):
    for field, values in fields.items():
        for value_id, value in enumerate(values):
            for position, tokens in enumerate(value):
                for token in set(tokens):
                    by_doc = index.setdefault((field, token), {})
                    by_doc.setdefault(docid, []).append((value_id, position))


def _merge(segments):
    # Resolve entire documents before indexing. A tombstone has no terms from
    # which to infer which older postings should be invalidated.
    latest = {}
    for _, records in sorted(segments, key=lambda item: item[0]):
        latest.update(records)
    index = {}
    for docid, fields in latest.items():
        if fields is not None:
            _index_document(index, docid, fields)
    return index


def _positions(index, field, alternatives):
    """One ordered position list per document value for a phrase slot."""
    positions = {}
    for token in alternatives:
        for docid, occurrences in index.get((field, token), {}).items():
            for value_id, position in occurrences:
                positions.setdefault((docid, value_id), []).append(position)
    # Several alternatives can point to exactly the same position.
    for key, group in positions.items():
        if len(group) > 1:
            positions[key] = sorted(set(group))
    return positions


def _gaps(columns, slop):
    """Yield a gap score for each accepted start in a single value."""
    first, *rest = columns
    for start in first:
        previous = start
        gap = 0
        for candidates in rest:
            # Taking the earliest strictly later position can only leave
            # more choices for every remaining slot.
            i = bisect_right(candidates, previous)
            if i == len(candidates):
                break
            current = candidates[i]
            gap += current - previous - 1
            if gap > slop:
                break
            previous = current
        else:
            yield gap


def _query(index, fields, phrase, slop, limit):
    if limit == 0:
        return []
    scores = {}
    for field in dict.fromkeys(fields):
        # Equal slots can share one position map, but each still requires
        # its own strictly increasing step in the chain.
        cache = {}
        slots = []
        for choices in phrase:
            tokens = frozenset(choices)
            if tokens not in cache:
                cache[tokens] = _positions(index, field, tokens)
            slots.append(cache[tokens])
        common = set(slots[0])
        for slot in slots[1:]:
            common.intersection_update(slot)
        for key in common:
            docid, _ = key
            columns = [slot[key] for slot in slots]
            for gap in _gaps(columns, slop):
                count, best = scores.get(docid, (0, gap))
                scores[docid] = (count + 1, min(best, gap))
    ranked = [(docid, count, best) for docid, (count, best) in scores.items()]
    ranked.sort(key=lambda row: (-row[1], row[2], row[0]))
    return ranked[:limit]


def search(segments, queries):
    """Answer queries against the merged segments, in input query order."""
    index = _merge(segments)
    return [_query(index, *query) for query in queries]
