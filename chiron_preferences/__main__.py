"""Review a fictional project with at most one explicit follow-up question."""
from argparse import ArgumentParser
from pathlib import Path
import sqlite3
import sys
from . import __version__
from . import core as c


def put(path,data):
    with path.open("xb") as out:
        out.write(data)


def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="action",required=True)
    for name,args in (
        ("init",("profile","destination")),("ingest",("ws","project","file")),
        ("advise",("ws","project","file")),("answer",("ws","project","request","question","response")),
        ("withdraw",("ws","project","source")),("source",("ws","project","source")),
        ("status",("ws","project")),("verify",("ws","project")),
        ("freeze",("ws","project","destination")),("restore",("snapshot","project","destination")),
    ):
        q=sub.add_parser(name)
        for field in args:
            q.add_argument(field,type=Path if field in ("profile","destination","ws","file","snapshot") else str)
        if name in ("source","withdraw","status"):
            q.add_argument("--context")
        if name=="answer":
            q.add_argument("--scope",choices=("project","context"),required=True)
    a=p.parse_args(argv)
    try:
        if a.action=="init":
            f=c.decode(c.raw(a.profile))
            c.profile(f)
            with c.connect(a.destination,f["project"],f) as (db,prof,s):
                result=c.status(db,prof,s)
        elif a.action=="restore":
            b=c.raw(a.snapshot/"snapshot.json",48*1024*1024)
            c.need(c.raw(a.snapshot/"SHA256",65)==(c.h(b)+"\n").encode(),"snapshot seal mismatch")
            obj=c.decode(b)
            c.need(obj["project"]==a.project,"snapshot project mismatch")
            test=sqlite3.connect(":memory:")
            try:
                c.setup(test,obj["profile"])
                c.replay(test,obj,a.project)
            finally:
                test.close()
            with c.connect(a.destination,a.project,obj["profile"]) as (db,prof,s):
                restored=c.replay(db,obj,a.project)
                result=c.verify(db,prof,restored)
        else:
            with c.connect(a.ws,a.project) as (db,prof,s):
                if a.action in {"ingest","advise"}:
                    result=c.change(db,prof,s,a.action,c.decode(c.raw(a.file)))
                elif a.action=="answer":
                    result=c.change(db,prof,s,a.action,{k:getattr(a,k) for k in ("request","question","response","scope")})
                elif a.action=="withdraw":
                    result=c.change(db,prof,s,a.action,{"source":a.source,"context":a.context})
                elif a.action=="source":
                    ctx=c.scope(a.context)
                    c.need(a.source in s["entries"] and a.source not in s["withdrawn"]
                           and s["entries"][a.source]["context"] in (None,ctx),"source unavailable in this scope")
                    item=s["entries"][a.source]
                    result={"source":item,"sha256":c.h(c.enc(item))}
                elif a.action=="verify":
                    result=c.verify(db,prof,s)
                elif a.action=="status":
                    result=c.status(db,prof,s,a.context)
                else:
                    c.verify(db,prof,s)
                    b=c.enc(c.snapshot(db,prof))
                    a.destination.mkdir(mode=0o700)
                    put(a.destination/"snapshot.json",b)
                    put(a.destination/"SHA256",(c.h(b)+"\n").encode())
                    result={"status":"FROZEN_PRIVATE_HISTORY","sha256":c.h(b),"events":c.latest(db)[0]}
    except c.Blocked as exc:
        print(str(exc),file=sys.stderr)
        return 2
    except (OSError,ValueError,TypeError,KeyError,RecursionError,sqlite3.Error):
        print("Local preference operation did not complete.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(c.enc(result))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
