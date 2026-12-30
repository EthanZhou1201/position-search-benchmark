"""Independent segment and phrase retrieval grading. Python 3.11+, no third-party imports."""
import argparse
import hashlib
import heapq
import math
import json
import marshal
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cases import groups, SCALE, verify_generators

VERSION="search-1"
MANUAL={"code_quality":7,"test_quality":7,"scope":3,"compliance":3}
CORE={"history","public_bug","versions","boundaries","revisions"}
def calibrate():
    # Use CPU time and coarse two-second bands. Wall time is only a watchdog.
    def sample():
        started=time.process_time()
        data=[((i*997)%7919,i) for i in range(150_000)]
        heapq.heapify(data)
        while data:
            heapq.heappop(data)
        return time.process_time()-started
    reference=min(sample(),sample())
    return round(reference,6),max(4,min(18,2*math.ceil(reference*14)))


def worker(path,tests,cpu):
    payload=marshal.dumps([args for _,args,_ in tests])
    cmd=[sys.executable,"-I","-B","-S",str(HERE/"worker.py"),str(path),str(cpu)]
    # Harbor can mount the verifier read-only. Use a disposable working
    # directory in the runtime's temp area, never next to the submitted file.
    with tempfile.TemporaryDirectory() as tmp:
        proc=subprocess.Popen(cmd,cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,start_new_session=os.name=="posix")
        try:
            data,_=proc.communicate(payload,timeout=cpu*2+3)
        except subprocess.TimeoutExpired:
            try:
                if os.name=="posix":
                    os.killpg(proc.pid,signal.SIGKILL)
                else:
                    proc.kill()
            except ProcessLookupError:
                pass
            proc.wait(timeout=3)
            return {"failure":"wall_timeout"}
        if proc.returncode:
            if os.name=="posix" and proc.returncode==-signal.SIGXCPU:
                return {"failure":"cpu_timeout"}
            return {"failure":"worker_exit","exit":proc.returncode}
        try:
            return json.loads(data)
        except ValueError:
            return {"failure":"invalid_reply"}


def mismatch(actual,answer):
    for i,(got,want) in enumerate(zip(actual,answer,strict=True)):
        for j in range(max(len(got),len(want))):
            val=got[j] if j<len(got) else None
            ref=list(want[j]) if j<len(want) else None
            if val!=ref:
                return {"status":"wrong_answer","query":i,"position":j,
                        "expected":ref,"actual":val}
    return None


def assess(path,digest):
    start=time.perf_counter()
    verify_generators()
    reference,budget=calibrate()
    rows=[]
    blockers=[]
    for name,weight,tests in groups():
        scale=name in SCALE
        begin=time.perf_counter()
        reply=worker(path,tests,budget)
        failures=[]
        correct=0
        if "failure" in reply:
            reason=reply["failure"]
            timed=reason in ("wall_timeout","cpu_timeout")
            if not timed or not scale:
                blockers.append(name+":"+reason)
        else:
            timed=reply["checked_cpu_s"]>budget
            outs=reply.pop("rows")
            if len(outs)!=len(tests):
                raise RuntimeError("worker returned wrong case count")
            for (label,_,answer),row in zip(tests,outs):
                if row["status"]=="returned":
                    row=mismatch(row.pop("batches"),answer)
                    if row is None:
                        correct+=1
                        continue
                if name in CORE or row["status"]!="wrong_answer":
                    blockers.append(label+":"+row["status"])
                failures.append({"case":label,**row})
            if timed and not scale:
                blockers.append(name+":cpu_timeout")
        if failures or ("failure" in reply and not timed):
            status="failed"
        elif timed:
            status="timeout"
        else:
            status="ok"
        rows.append({"group":name,"category":"scale" if scale else "semantics",
                     "correct":correct,"cases":len(tests),
                     "segments":sum(len(t[1][0]) for t in tests),
                     "queries":sum(len(t[1][1]) for t in tests),
                     "status":status, "elapsed_s":round(time.perf_counter()-begin,6),
                     "points":weight if status=="ok" else 0,"maximum":weight,
                     "failures":failures,**reply})
    subtotal={c:sum(r["points"] for r in rows if r["category"]==c)
              for c in ("semantics","scale")}
    return {"version":VERSION,"sha256":digest,"python":sys.version.split()[0],
            "elapsed_s":round(time.perf_counter()-start,6),"groups":rows,
            "calibration_s":reference,"cpu_limit_s":budget,"wall_limit_s":2*budget+3,
            "auto":{"points":sum(subtotal.values()),"maximum":80,**subtotal},
            "auto_blockers":blockers}


def combine(report,review):
    reasons=report["auto_blockers"].copy()
    points=None
    if review is not None:
        if not isinstance(review,dict) or set(review)!=set(MANUAL)|{"blocking_reasons"}:
            raise ValueError("review keys do not match RUBRIC.md")
        for key,cap in MANUAL.items():
            if type(review[key]) is not int or not 0<=review[key]<=cap:
                raise ValueError(f"{key} must be an integer 0..{cap}")
        extra=review["blocking_reasons"]
        if type(extra) is not list or not all(type(x) is str and x.strip() for x in extra):
            raise ValueError("blocking_reasons must be a list of nonempty strings")
        points=sum(review[key] for key in MANUAL)
        reasons.extend(extra)
    raw=None if points is None else points+report["auto"]["points"]
    return {**report,"manual":{"points":points,"maximum":20,"weights":MANUAL,"review":review},
            "blocking_reasons":reasons,"raw_total":raw,
            "total":None if raw is None else (0 if reasons else raw),
            "status":"blocked" if reasons else ("pending_review" if points is None else "graded")}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("search",type=Path)
    cli.add_argument("--review",type=Path)
    cli.add_argument("--reuse",type=Path)
    args=cli.parse_args()
    path=args.search.resolve(strict=True)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if args.reuse:
        report=json.loads(args.reuse.read_text(encoding="utf-8"))
        if report["sha256"]!=digest or report["version"]!=VERSION:
            raise ValueError("different source or judge version")
    else:
        report=assess(path,digest)
    review=json.loads(args.review.read_text(encoding="utf-8")) if args.review else None
    print(json.dumps(combine(report,review),sort_keys=True))


if __name__=="__main__":
    try:
        main()
    except (OSError,TypeError,KeyError,ValueError,RuntimeError) as exc:
        print(json.dumps({"status":"grader_error","error":str(exc)}))
        sys.exit(2)
