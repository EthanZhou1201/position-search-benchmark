"""Evaluate a single group. Only the parent has the expected answers."""
import contextlib
import importlib.util
import json
import marshal
import os
import sys
import time


class Silent:
    printed=False

    def write(self,text):
        self.printed |= bool(text)
        return len(text)

    def flush(self):
        pass


def run():
    if os.name=="posix":
        import resource
        limit=int(sys.argv[2])
        resource.setrlimit(resource.RLIMIT_CPU,(limit+1,limit+2))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    frames=marshal.load(sys.stdin.buffer)
    sink=Silent()
    rows=[]
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        spec=importlib.util.spec_from_file_location("search",sys.argv[1])
        mod=importlib.util.module_from_spec(spec)
        sys.modules["search"]=mod
        spec.loader.exec_module(mod)
        if sink.printed:
            return {"failure":"import_output"}
        fn=getattr(mod,"search",None)
        if not callable(fn):
            return {"failure":"missing_search"}
        simulated=0.0
        measured=0.0
        for i,(segments,queries) in enumerate(frames):
            # Value-only format detects changes inside vectors, maps and lists.
            original=marshal.dumps((segments,queries),2)
            limits=[q[3] for q in queries]
            sink.printed=False
            cpu0=time.process_time()
            started=time.perf_counter()
            try:
                if i%2:
                    result=fn(segments,queries)
                else:
                    result=fn(segments=segments,queries=queries)
            except BaseException as exc:
                row={"status":"exception","error":type(exc).__name__[:64]}
            else:
                row=None
            measured+=time.perf_counter()-started
            simulated+=time.process_time()-cpu0
            if row is None:
                if (type(result) is not list or len(result)!=len(limits)
                        or any(type(batch) is not list or len(batch)>limit
                               for batch,limit in zip(result,limits))
                        or sum(map(len,result))>2_000_000
                        or any(type(x) is not tuple or len(x)!=3 or
                               type(x[0]) is not int or not 1<=x[0]<=10**9 or
                               type(x[1]) is not int or x[1]<1 or
                               type(x[2]) is not int or x[2]<0
                               for batch in result for x in batch)):
                    row={"status":"invalid_report"}
                else:
                    row={"status":"returned","batches":[batch.copy() for batch in result]}
            if sink.printed:
                row={"status":"function_output"}
            if marshal.dumps((segments,queries),2)!=original:
                row={"status":"input_changed"}
            rows.append(row)
    return {"rows":rows,"checked_cpu_s":round(simulated,6),
            "checked_wall_s":round(measured,6)}



if __name__=="__main__":
    channel=os.fdopen(os.dup(1),"w",encoding="ascii")
    with open(os.devnull,"w") as null:
        os.dup2(null.fileno(),1)
        os.dup2(null.fileno(),2)
        before=time.process_time()
        try:
            reply=run()
        except BaseException as exc:
            reply={"failure":"load_error","error":type(exc).__name__[:64]}
        reply["cpu_s"]=round(time.process_time()-before,6)
        channel.write(json.dumps(reply,separators=(",",":")))
        channel.close()
