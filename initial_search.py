"""In-memory segment merger and positional phrase retrieval."""

from bisect import bisect_left


def _index_document(index, docid, fields):
    for field, values in fields.items():
        for value_id, value in enumerate(values):
            for position, tokens in enumerate(value):
                for token in tokens:
                    by_doc = index.setdefault((field, token), {})
                    by_doc.setdefault(docid, []).append((value_id, position))


def _merge(segments):
    index = {}
    for _, records in sorted(segments, key=lambda item: item[0]):
        block = {}
        deleted = set()
        for docid, fields in dict(records).items():
            if fields is None:
                deleted.add(docid)
            else:
                _index_document(block, docid, fields)
        for key, incoming in block.items():
            by_doc = index.setdefault(key, {})
            for docid in deleted.intersection(by_doc):
                del by_doc[docid]
            by_doc.update(incoming)
    return index


def _positions(index, field, alternatives):
    """One ordered position list per document value for a phrase slot."""
    positions = {}
    for token in alternatives:
        for docid, occurrences in index.get((field, token), {}).items():
            for value_id, position in occurrences:
                positions.setdefault((docid, value_id), []).append(position)
    for group in positions.values():
        group.sort()
    return positions


def _gaps(columns, slop):
    """Yield a gap score for each accepted start in a single value."""
    first, *rest = columns
    for start in first:
        previous = start
        gap = 0
        for candidates in rest:
            i = bisect_left(candidates, previous)
            if i == len(candidates):
                break
            current = candidates[i]
            gap = max(gap, current - previous - 1)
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
        slots = [_positions(index, field, choices) for choices in phrase]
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
    ranked.sort(key=lambda row: (-row[1], row[0], row[2]))
    return ranked[:limit]


def search(segments, queries):
    """Answer queries against the merged segments, in input query order."""
    index = _merge(segments)
    return [_query(index, *query) for query in queries]
