"""In-memory segment merger and positional phrase retrieval."""


def _index_document(index, docid, fields):
    for field, values in fields.items():
        for value_id, value in enumerate(values):
            key = docid, value_id
            for position, tokens in enumerate(value):
                # Per-token lists stay strictly increasing within each value.
                for token in set(tokens):
                    by_value = index.setdefault((field, token), {})
                    by_value.setdefault(key, []).append(position)


def _merge(segments):
    # Select whole records before building any postings. Retaining tombstones
    # here prevents a later input segment with a lower ID reviving a document.
    latest = {}
    for segment_id, records in segments:
        for docid, fields in records:
            if docid not in latest or segment_id >= latest[docid][0]:
                latest[docid] = segment_id, fields

    index = {}
    for docid, (_, fields) in latest.items():
        if fields is not None:
            _index_document(index, docid, fields)
    return index


def _positions(slot, key):
    """OR alternatives at a single document value, counting each position once."""
    if len(slot) == 1:
        return slot[0].get(key, ())
    positions = set()
    for postings in slot:
        positions.update(postings.get(key, ()))
    return sorted(positions)


def _gaps(columns, slop):
    """Compute earliest complete endpoints by propagating suffixes backwards."""
    # Positions that can finish a suffix form a prefix of its position list:
    # an earlier match can always reuse the later match's continuation.
    ends = columns[-1]
    for i in range(len(columns) - 2, -1, -1):
        following = columns[i + 1]
        earlier_ends = []
        j = 0
        for position in columns[i]:
            # Use the first strictly later position. It leaves at least as
            # many continuation choices as any other position, so its end
            # is earliest. Do not consume it: adjacent starts may share it.
            while j < len(ends) and following[j] <= position:
                j += 1
            if j == len(ends):
                break
            earlier_ends.append(ends[j])
        if not earlier_ends:
            return
        ends = earlier_ends

    width = len(columns) - 1
    for start, end in zip(columns[0], ends):
        gap = end - start - width
        if gap <= slop:
            yield gap


def _field_hits(index, field, choices, slop):
    slots = []
    for alternatives in choices:
        slot = [index[field, word] for word in alternatives if (field, word) in index]
        if not slot:
            return
        slots.append(slot)

    # Every match must occur in the smallest slot's union of document values.
    pivot = min(slots, key=lambda slot: sum(map(len, slot)))
    keys = pivot[0] if len(pivot) == 1 else set().union(*pivot)
    for key in keys:
        columns = []
        for slot in slots:
            positions = _positions(slot, key)
            if not positions:
                break
            columns.append(positions)
        else:
            for gap in _gaps(columns, slop):
                yield key[0], gap


def _query(index, fields, phrase, slop, limit):
    if limit == 0:
        return []
    choices = [set(slot) for slot in phrase]
    scores = {}
    for field in dict.fromkeys(fields):
        for docid, gap in _field_hits(index, field, choices, slop):
            count, best = scores.get(docid, (0, gap))
            scores[docid] = count + 1, min(best, gap)
    ranked = [(docid, count, best) for docid, (count, best) in scores.items()]
    ranked.sort(key=lambda row: (-row[1], row[2], row[0]))
    return ranked[:limit]


def search(segments, queries):
    """Answer queries against the merged segments, in input query order."""
    index = _merge(segments)
    return [_query(index, *query) for query in queries]
