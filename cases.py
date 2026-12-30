"""Small exhaustive search oracle plus explicit, metamorphic and scale witnesses."""
from collections import Counter
from itertools import combinations
from random import Random


def value(*positions):
    return [([] if p is None else [p] if type(p) is str else list(p)) for p in positions]


def f(*positions):
    return {"f":[value(*positions)]}


def query(*slots,fields=("f",),s=0,k=9):
    return (list(fields),value(*slots),s,k)


def docs(*records):
    return [(1,list(records))]


def latest(segments):
    # Compare each record's (segment id, within-segment ordinal), per document.
    versions={}
    for sid,records in segments:
        for j,(docid,fields) in enumerate(records):
            if docid not in versions or (sid,j)>versions[docid][0]:
                versions[docid]=((sid,j),fields)
    return {d:fields for d,(_,fields) in versions.items() if fields is not None}


def model(segments,queries):
    """Enumerate every strictly increasing position chain. Only for short values."""
    live=latest(segments)
    result=[]
    for selected,phrase,slop,limit in queries:
        slots=list(map(set,phrase))
        k=len(slots)
        rank=[]
        for docid,fields in live.items():
            gaps=[]
            for key in set(selected):
                for positions in fields.get(key,[]):
                    assert len(positions)<=20
                    end={}
                    for chain in combinations(range(len(positions)),k):
                        if all(not slot.isdisjoint(positions[p]) for slot,p in zip(slots,chain)):
                            start=chain[0]
                            end[start]=min(end.get(start,len(positions)),chain[-1])
                    for start,last in end.items():
                        gap=last-start+1-k
                        if gap<=slop:
                            gaps.append(gap)
            if gaps:
                rank.append((-len(gaps),min(gaps),docid))
        result.append([(docid,-count,gap) for count,gap,docid in sorted(rank)[:limit]])
    return result


def check(label,segments,queries,expected):
    actual=model(segments,queries)
    assert actual==expected,(label,actual,expected)
    return label,(segments,queries),expected


def history():
    return [
        check("public-terms",docs((7,{"f":[value("p","p"),value("p")]}),(4,f("p")),(1,f("P"))),
              [query("p",k=3),query("p",k=1),query("missing",k=10)],
              [[(7,3,0),(4,1,0)],[(7,3,0)],[]]),
        check("public-gap",[(2,[(1,{"t":[value("a","b","a",None,"b")]}),
                               (8,{"t":[value("b","a")]})])],
              [query("a","b",fields=["t"],s=i) for i in range(2)], [[(1,1,0)],[(1,2,0)]]),
        check("public-isolation",docs((1,{"title":[value("a")],"body":[value(None,"b")]}),
                                       (2,{"title":[value("a"),value(None,"b")]}),
                                       (3,{"body":[value("a","b")]})),
              [query("a","b",fields=["title","body"],s=100,k=10)], [[(3,1,0)]]),
        check("no-queries",docs((1,f("a"))),[],[]),
        check("no-segments",[],[query("a"),query("x","y")],[[],[]]),
        check("numbers",docs((10**9,f("x")),(12,f("x")),(3,f("x"))),
              [query("x",k=2),query("x",k=0)],[[(3,1,0),(12,1,0)],[]]),
        check("single-slop",docs((5,f("a",None,"a"))),
              [query("a",s=10**9),query("a")],[[(5,2,0)],[(5,2,0)]]),
        check("literal-case",docs((8,f("p","P")),(3,{"F":[value("p","P")]})),
              [query("p","P"),query("P","p")],[[(8,1,0)],[]]),
    ]


def public_bug():
    return [
        check("public-replace",[(9,[(17,{"body":[value("暖灯")]}),(21,None)]),
                                (3,[(17,{"title":[value("蓝色","灯")]}),(21,{"title":[value("灯")]})])],
              [query("蓝色","灯",fields=["title"],k=5),query("灯",fields=["title"],k=5),
               query("暖灯",fields=["body"],k=5)],[[],[],[(17,1,0)]]),
        check("public-synonyms",docs((8,{"title":[value(("蓝","蓝色","蓝"),"灯")]})),
              [query(("蓝色","蓝","蓝"),"灯",fields=["title"])],[[(8,1,0)]]),
        check("public-repeat",docs((5,f("a","a","a"))),
              [query("a","a")],[[(5,2,0)]]),
        check("public-total",docs((9,f("a",None,"b",None,"c"))),
              [query("a","b","c",s=i,k=3) for i in (1,2)],[[],[(9,1,2)]]),
    ]


def versions():
    return [
        check("latest-delete",[(1,[(3,f("old"))]),(2,[(3,None)])],[query("old")],[[]]),
        check("empty-replacement",[(8,[(2,{})]),(4,[(2,f("x"))])],[query("x")],[[]]),
        check("last-record",docs((1,f("x")),(1,None),(1,f("y")),(2,f("x")),(2,None)),
              [query("x"),query("y")],[[],[(1,1,0)]]),
        check("recreate",[(20,[(9,None)]),(2,[(9,f("x"))]),(21,[(9,f("y"))])],
              [query("x"),query("y")],[[],[(9,1,0)]]),
        check("independent-heads",[(10,[(2,f("x"))]),(1,[(2,None),(3,f("b"))]),(5,[(4,f("c"))])],
              [query(("x","b","c"))],[[(2,1,0),(3,1,0),(4,1,0)]]),
        check("value-gone",[(1,[(2,{"f":[value("a"),value("x")]})]),(10,[(2,f("a"))])],
              [query("x"),query("a")],[[],[(2,1,0)]]),
        check("prevent-splice",[(1,[(3,f("a","b"))]),(2,[(3,f(None,"b"))])],
              [query("a","b"),query("b")],[[],[(3,1,0)]]),
        check("field-cleared",[(1,[(4,f("a"))]),(10**9,[(4,{"f":[]})])],[query("a")],[[]]),
    ]


def boundaries():
    return [
        check("two-fields",docs((1,{"f":[value("a")],"g":[value(None,"b")]})),
              [query("a","b",fields=["f","g"],s=10**9)],[[]]),
        check("two-values",docs((3,{"f":[value("a"),value(None,"b")] })),
              [query("a","b",s=10**9)],[[]]),
        check("identical-values",docs((2,{"f":[value("a","b")]*3})),
              [query("a","b")],[[(2,3,0)]]),
        check("repeat-field",docs((1,{"f":[value("a")],"g":[value("a")]})),
              [query("a",fields=["f","g","f","g","missing"])],[[(1,2,0)]]),
        check("empty-shapes",docs((3,{"f":[[],value(None),value("a")]}),(2,{"f":[]}),(5,{})),
              [query("a")],[[(3,1,0)]]),
        check("first-last",docs((3,f("a",None,None,None,"b"))),
              [query("a","b",s=2),query("a","b",s=3)],[[],[(3,1,3)]]),
        check("unicode-literal",docs((1,f("é")),(2,f("e\u0301"))),
              [query("é"),query("e\u0301")],[[(1,1,0)],[(2,1,0)]]),
        check("field-minimum",docs((5,{"f":[value("a",None,"b")],"g":[value("a","b")]})),
              [query("a","b",fields=["f","g"],s=1)],[[(5,2,0)]]),
    ]


def positions():
    return [
        check("single-synonyms",docs((2,f(("a","a","x"),"a"))),
              [query(("a","x","x"))],[[(2,2,0)]]),
        check("one-position",docs((5,f(("a","b")))),[query("a","b",s=10**9)],[[]]),
        check("repeated-slot",docs((1,f("a","a","a","a","a"))),
              [query("a","a","a")],[[(1,3,0)]]),
        check("later-earliest",docs((4,f("a",("b","a"),"b",None,"c","c"))),
              [query("a","b","c",s=1),query("a","b","c",s=3)],[[(4,1,1)],[(4,2,1)]]),
        check("many-paths",docs((3,f("a","b","b","c","c"))),
              [query("a","b","c",s=10**9)],[[(3,1,1)]]),
        check("shared-suffix",docs((9,f("a","a","a","b","c"))),
              [query("a","b","c",s=2),query("a","b","c",s=1)],[[(9,3,0)],[(9,2,0)]]),
        check("long-phrase",docs((8,f(*(["a"]*16)))),[query(*(["a"]*16))],[[(8,1,0)]]),
        check("multi-gap",docs((4,f("a",None,"b",None,None,"c",None,"d"))),
              [query("a","b","c","d",s=j) for j in (3,4)],[[],[(4,1,4)]]),
    ]


def ranking():
    ties=docs((12,f("a","b")),(2,f("a",None,"b")),(4,f("a","b")))
    return [
        check("gap-before-id",ties,[query("a","b",s=1)],[[(4,1,0),(12,1,0),(2,1,1)]]),
        check("top-cut",ties,[query("a","b",s=1,k=1),query("a","b",s=1,k=2)],
              [[(4,1,0)],[(4,1,0),(12,1,0)]]),
        check("hits-first",docs((3,f("a","b")),(8,f("a",None,"b","a",None,"b"))),
              [query("a","b",s=1,k=1)],[[(8,2,1)]]),
        check("aggregate-first",docs((1,f("a","a")),(2,{"f":[value("a")],"g":[value("a","a")]})),
              [query("a",fields=["f","g"],k=1)],[[(2,3,0)]]),
        check("best-among-values",docs((5,{"f":[value("a",None,"b"),value("a","b")]})),
              [query("a","b",s=1)],[[(5,2,0)]]),
        check("repeated-query",ties,[query("a","b",k=1),query("a","b",k=0),query("a","b",k=1)],
              [[(4,1,0)],[],[(4,1,0)]]),
        check("tied-ids",docs(*[(i,f("x")) for i in (99,12,10,1,2)]),
              [query("x",k=3)],[[(1,1,0),(2,1,0),(10,1,0)]]),
        check("slop-reorders",docs((7,f("a","b")),(8,f("a",None,"b","a",None,"b"))),
              [query("a","b",s=i) for i in (0,1)],[[(7,1,0)],[(8,2,1),(7,1,0)]]),
    ]


def variants():
    for seed in range(32):
        rng=Random(22731000+seed)
        vocab=("a","a","b","c","A")
        def terms(m=1):
            return [rng.choice(vocab) for _ in range(rng.randint(m,3))]
        def fields():
            if rng.random()<.15:
                return None
            return {key:[[terms(0) for _ in range(rng.randrange(8))]
                         for _ in range(rng.randint(1,2))]
                    for key in ("f","g") if rng.random()<.8}
        segments=[(s,[(rng.randint(1,7),fields()) for _ in range(rng.randint(2,8))])
                  for s in rng.sample(range(1,99),5)]
        queries=[([rng.choice(("f","g","u")) for _ in range(rng.randint(1,3))],
                  [terms() for _ in range(rng.randint(1,4))],
                  rng.randint(0,6),rng.randint(0,7)) for _ in range(18)]
        expected=model(segments,queries)
        # Reverse segment order, never the write order within a segment.
        reverse=segments[::-1]
        # Double synonyms, field selectors and slot alternatives, not positions.
        doubled=[]
        for sid,records in segments:
            extra=[]
            for docid,doc in records:
                if doc is not None:
                    doc={k:[[p+p for p in val] for val in values] for k,values in doc.items()}
                extra.append((docid,doc))
            doubled.append((sid,extra))
        other=[(fs+fs,[slot+slot for slot in phrase],s,k) for fs,phrase,s,k in queries]
        for tag,args in [("base",(segments,queries)),("reverse",(reverse,queries)),
                         ("double",(doubled,other))]:
            assert model(*args)==expected,(tag,seed)
            yield f"{tag}-{seed:02d}",args,expected


def runs(n=125000):
    segments=docs((7,{"f":[[["x"] for _ in range(n)]]}))
    queries=[query(*(["x"]*16),s=10**9)]
    return (segments,queries),[[(7,n-15,0)]]


def suffix(n=90000):
    stream=[["a","A"] for _ in range(n)]+[[] for _ in range(5)]+[["b"]]
    stream.extend([[] for _ in range(7)]+[["c"]])
    segments=docs((3,{"f":[stream]}))
    queries=[query(("a","A"),"b","c",s=budget) for budget in (11,12,13,10**9)]
    return (segments,queries),[[],[(3,1,12)],[(3,2,12)],[(3,n,12)]]


def sparse(n=20000):
    # One hundred thousand distinct terms, one document per term.
    records=[(i+1,f(f"w{i}")) for i in reversed(range(n*5))]
    queries=[]
    expected=[]
    for j in range(n):
        codes=[j+r*n for r in reversed(range(5))]
        queries.append(query(tuple(f"w{i}" for i in codes),k=3))
        expected.append([(j+r*n+1,1,0) for r in range(3)])
    return (docs(*records),queries),expected


def revisions(n=20000):
    segments=[]
    live=[]
    recreated=[]
    for i in range(1,n+1):
        # 40,000 segments and 100,000 records. Higher segment appears first.
        if i%3==0:
            last=None
        elif i%3==1:
            last=f("live")
            live.append((i,1,0))
        else:
            last={"body":[value("return")]}
            recreated.append((i,1,0))
        segments.append((i+n,[(i,f("lost")),(i,None),(i,last)]))
        segments.append((i,[(i,f("old")),(i,f("ghost"))]))
    queries=[query(("old","ghost","lost"),k=100000),query("live",k=100000),
             query("return",fields=["body"],k=100000)]
    return (segments,queries),[[],live,recreated]


def ties(n=40000):
    records=[]
    for i in reversed(range(1,n+1)):
        gap=3-(i%4)
        records.append((i,f("a",*([None]*gap),"b","c")))
    # Bucket order follows increasing gap, then integer id.
    expected=[]
    queries=[]
    for budget,limit in [(3,n//2+1),(1,n),(3,n),(0,1)]:
        ordered=[(i,1,g) for g in range(budget+1) for i in range(1,n+1) if 3-i%4==g]
        expected.append(ordered[:limit])
        queries.append(query("a","b","c",s=budget,k=limit))
    return (docs(*records),queries),expected


def volume(segments,queries):
    """Validate the independent input-volume caps on materialized stress traces."""
    assert len(segments)<=40000 and sum(len(records) for _,records in segments)<=100000
    sizes=[0]*4
    for _,records in segments:
        for _,doc in records:
            if doc is None:
                continue
            sizes[0]+=len(doc)
            for values in doc.values():
                sizes[1]+=len(values)
                for positions in values:
                    sizes[2]+=len(positions)
                    sizes[3]+=sum(map(len,positions))
    assert max(sizes)<=400000
    postings=Counter()
    for fields in latest(segments).values():
        for key,values in fields.items():
            for positions in values:
                for terms in positions:
                    for word in set(terms):
                        postings[key,word]+=1
    assert len(queries)<=20000 and sum(len(slot) for _,q,_,_ in queries for slot in q)<=200000
    accesses=sum(postings[key,word] for selected,phrase,_,_ in queries for key in set(selected)
                 for slot in phrase for word in set(slot))
    assert accesses<=2000000
    return accesses


SCALE={"runs","suffix","sparse","revisions","ties"}


def verify_generators():
    for fn,size in [(runs,18),(suffix,5),(sparse,8),(revisions,10),(ties,13)]:
        inputs,want=fn(size)
        assert model(*inputs)==want,fn.__name__


def groups():
    for fn,weight in [(history,8),(public_bug,4),(versions,8),(boundaries,8),
                      (positions,8),(ranking,8),(variants,16)]:
        yield fn.__name__,weight,list(fn())
    for fn in (runs,suffix,sparse,revisions,ties):
        inputs,want=fn()
        volume(*inputs)
        yield fn.__name__,4,[(fn.__name__,inputs,want)]
