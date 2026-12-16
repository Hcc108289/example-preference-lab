"""Scoped immutable-event workbook for explicit local preference demos."""
from contextlib import contextmanager
from hashlib import sha256
from unicodedata import normalize
import json
import re
import sqlite3
import stat
from .preferences import recommend

ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
WORDS={"A","B","BOTH","NEITHER","UNCERTAIN"}
CAP=64*1024
MAX_EVENTS=512
PROFILE="chiron.profile.v1"
DEMO="chiron.demo.v1"
CASE="chiron.case.v1"
SNAPSHOT="chiron.snapshot.v1"
ZERO="0"*64


class Blocked(ValueError):
    pass


def need(c,m):
    if not c:
        raise Blocked(m)


def h(b):
    return sha256(b).hexdigest()


def enc(d):
    return (json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def decode(b):
    def object_(pairs):
        d=dict(pairs)
        need(len(d)==len(pairs),"duplicate JSON key")
        return d
    def reject(_):
        raise Blocked("invalid JSON number")
    return json.loads(b.decode("utf-8-sig"),object_pairs_hook=object_,parse_constant=reject)


def raw(path,limit=CAP):
    i=path.lstat()
    need(stat.S_ISREG(i.st_mode) and not getattr(i,"st_file_attributes",0)&0x400 and i.st_size<=limit,
         "unsafe file or size")
    with path.open("rb") as f:
        b=f.read(limit+1)
    need(len(b)==i.st_size,"file changed while reading")
    return b


def identifier(s):
    need(isinstance(s,str) and ID.fullmatch(s),"invalid local identifier")
    return s


def scope(s):
    return None if s is None else identifier(s)


def fields(d,k):
    need(isinstance(d,dict) and set(d)==set(k),"unexpected input fields")


def profile(d):
    fields(d,("schema","project","catalog","hypotheses","exceptions"))
    need(d["schema"]==PROFILE,"invalid profile schema")
    identifier(d["project"])
    questions=d["catalog"]
    need(isinstance(questions,list) and 2<=len(questions)<=64,"invalid catalog size")
    ids=[]
    pairs=set()
    for q in questions:
        fields(q,("id","a","b"))
        ids.append(identifier(q["id"]))
        need(all(isinstance(t,str) and 1<=len(t)<=1024 and "\0" not in t for t in (q["a"],q["b"]))
             and q["a"]!=q["b"],"invalid A/B options")
        semantic=tuple(sorted(" ".join(normalize("NFC",q[k]).split()) for k in ("a","b")))
        need(all(semantic) and semantic[0]!=semantic[1] and semantic not in pairs,
             "duplicate or reversed A/B question")
        pairs.add(semantic)
    need(len(ids)==len(set(ids)),"duplicate catalog ID")
    hy=d["hypotheses"]
    need(isinstance(hy,dict) and 1<=len(hy)<=32,"invalid hypothesis size")
    for i,q in hy.items():
        identifier(i)
        fields(q,ids)
        need(all(v in ("A","B") for v in q.values()),"invalid hypothesis prediction")
    e=d["exceptions"]
    need(isinstance(e,list) and all(i in ids for i in e) and len(set(e))==len(e),"invalid exceptions")
    need(len(enc(d))<=CAP,"oversized profile")


def choices(p):
    return {x["id"]:x for x in p["catalog"]}


def history():
    return {"rule_version":1,"counter":0,"entries":{},"withdrawn":[],"requests":{}}


def applicable(d,ctx):
    if d["context"] is None:
        return {**d,"context":ctx}
    return d


def advice(p,s,c,asked=(),budget=1):
    q=choices(p)
    ctx=c["context"]
    demos=[applicable(d,ctx) for d in s["entries"].values()
           if (d["context"] is None or d["context"]==ctx) and d["question"] not in p["exceptions"]]
    # Hard-declared exception must never be chosen as an automatic probe.
    catalog=[i for i in q if i not in p["exceptions"] or i==c["task"]]
    result=recommend(p["project"],c["task"],list(q),p["hypotheses"],demos,
                     asked=tuple(asked)+tuple(i for i in q if i not in catalog),
                     budget=budget,exception=c["exception"] or c["task"] in p["exceptions"],
                     withdrawn=s["withdrawn"],context=ctx)
    if result["status"]=="ASK":
        proposed=result["question"]
        need(proposed in catalog and proposed!=c["task"] and proposed not in asked,"invalid proposed question")
        result={**result,"options":q[proposed]}
    elif result["status"]=="SUGGEST":
        label=result["choice"]
        need(label in ("A","B"),"invalid suggested choice")
        result={**result,"selected_text":q[c["task"]][label.lower()]}
    return result


def demo(p,s,d,internal=False):
    fields(d,("schema","project","question","source","answer","authorized","context"))
    need(d["schema"]==DEMO and d["project"]==p["project"] and d["authorized"] is True,
         "demonstration is unauthorized or belongs to another project")
    source=identifier(d["source"])
    need(internal or not source.startswith("reply."),"reserved source id")
    need(d["question"] in choices(p) and d["answer"] in WORDS,"unknown question or answer")
    scope(d["context"])
    existing=s["entries"].get(source)
    if existing is not None:
        need(existing==d,"source id already represents other evidence")
        return {"status":"UNCHANGED","rule_version":s["rule_version"]}
    s["entries"][source]=d
    s["rule_version"]+=1
    return {"status":"INGESTED","source":source,"rule_version":s["rule_version"]}


def transition(p,s,action,d):
    if action=="ingest":
        return demo(p,s,d)
    if action=="advise":
        fields(d,("schema","project","task","context","exception"))
        need(d["schema"]==CASE and d["project"]==p["project"] and type(d["exception"]) is bool
             and d["task"] in choices(p),"invalid case or project")
        scope(d["context"])
        for i,r in s["requests"].items():
            if r["case"]==d and r["rule_version"]==s["rule_version"]:
                return {**r["result"],"request":i,"rule_version":r["rule_version"],"reused":True}
        answer=advice(p,s,d)
        s["counter"]+=1
        i="r"+str(s["counter"])
        s["requests"][i]={"case":d,"rule_version":s["rule_version"],"result":answer}
        return {**answer,"request":i,"rule_version":s["rule_version"],"reused":False}
    if action=="answer":
        fields(d,("request","question","response","scope"))
        i=identifier(d["request"])
        row=s["requests"].get(i)
        need(row is not None and row["rule_version"]==s["rule_version"]
             and row["result"]["status"]=="ASK","question is stale, already answered, or absent")
        need(d["question"]==row["result"]["question"],"answer does not match the asked question")
        response=d["response"]
        need(response in WORDS and d["scope"] in ("context","project"),"invalid answer or scope")
        ctx=row["case"]["context"]
        need(d["scope"]!="context" or ctx is not None,"context scope requires a named context")
        source="reply."+i
        demo(p,s,{"schema":DEMO,"project":p["project"],"question":d["question"],"source":source,
                  "answer":response,"authorized":True,"context":ctx if d["scope"]=="context" else None},True)
        result=advice(p,s,row["case"],asked=(d["question"],),budget=0) if response in ("A","B") else {
            "status":"HUMAN","reason":"nonbinary_response","sources":[]}
        need(result["status"]!="ASK","no further question may be issued")
        row.update(rule_version=s["rule_version"],result=result)
        return {**result,"request":i,"rule_version":s["rule_version"],"recorded_source":source}
    if action=="withdraw":
        fields(d,("source","context"))
        i=identifier(d["source"])
        ctx=scope(d["context"])
        need(i in s["entries"] and i not in s["withdrawn"]
             and s["entries"][i]["context"]==ctx,"source unavailable in this scope")
        affected=[r for r,x in s["requests"].items() if i in x["result"].get("sources",[])]
        s["withdrawn"].append(i)
        s["rule_version"]+=1
        return {"status":"WITHDRAWN","rule_version":s["rule_version"],"affected_requests":affected,
                "all_pending_requests_require_refresh":True}
    raise Blocked("unknown event")


def state(db):
    p,s=db.execute("SELECT profile,state FROM workspace").fetchone()
    return decode(p),decode(s)


def latest(db):
    row=db.execute("SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    return row if row else (0,ZERO)


def setup(db,p):
    profile(p)
    db.execute("CREATE TABLE workspace (profile BLOB,state BLOB)")
    db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY,action TEXT,payload BLOB,hash TEXT)")
    db.execute("INSERT INTO workspace VALUES (?,?)",(enc(p),enc(history())))


@contextmanager
def connect(folder,project,fresh=None):
    path=folder/"chiron.sqlite"
    if fresh is not None:
        folder.mkdir(mode=0o700)
        db=sqlite3.connect(path,timeout=5)
    else:
        info=path.lstat()
        need(stat.S_ISREG(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400,"invalid workspace")
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True,timeout=5)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if fresh is not None:
                setup(db,fresh)
            p,s=state(db)
            need(p["project"]==identifier(project),"workspace project mismatch")
            yield db,p,s
    finally:
        db.close()


def change(db,p,s,a,d):
    n,prev=latest(db)
    need(n<MAX_EVENTS,"event budget exhausted")
    out=transition(p,s,a,d)
    if out.get("status")=="UNCHANGED" or out.get("reused") is True:
        return out
    b=enc(d)
    checksum=h(enc([n+1,a,prev,h(b),h(enc(s)),h(enc(p))]))
    db.execute("INSERT INTO events VALUES (?,?,?,?)",(n+1,a,b,checksum))
    db.execute("UPDATE workspace SET state=?",(enc(s),))
    return out


def snapshot(db,p):
    return {"schema":SNAPSHOT,"project":p["project"],"profile":p,
            "events":[{"seq":n,"action":a,"payload":decode(b),"hash":hx}
                      for n,a,b,hx in db.execute("SELECT * FROM events ORDER BY seq")]}


def replay(db,obj,project):
    fields(obj,("schema","project","profile","events"))
    need(obj["schema"]==SNAPSHOT and obj["project"]==project and obj["profile"]["project"]==project,
         "wrong snapshot project")
    profile(obj["profile"])
    need(isinstance(obj["events"],list) and len(obj["events"])<=MAX_EVENTS,"invalid event count")
    p,s=state(db)
    need(p==obj["profile"],"snapshot profile mismatch")
    for e in obj["events"]:
        fields(e,("seq","action","payload","hash"))
        need(type(e["seq"]) is int and len(enc(e["payload"]))<=CAP,"invalid event size/sequence")
        change(db,p,s,e["action"],e["payload"])
        need(latest(db)==(e["seq"],e["hash"]),"replay event digest mismatch")
    return s


def verify(db,p,s):
    obj=snapshot(db,p)
    copy=sqlite3.connect(":memory:")
    try:
        setup(copy,p)
        need(replay(copy,obj,p["project"])==s,"replay state differs")
    finally:
        copy.close()
    return {"status":"VERIFIED","events":latest(db)[0],"rule_version":s["rule_version"]}


def status(db,p,s,ctx=None):
    ctx=scope(ctx)
    visible=[i for i,d in s["entries"].items() if d["context"] in (None,ctx) and i not in s["withdrawn"]]
    pending=[i for i,r in s["requests"].items() if r["rule_version"]==s["rule_version"] and r["case"]["context"]==ctx
             and r["result"]["status"]=="ASK"]
    return {"project":p["project"],"profile_sha256":h(enc(p)),"rule_version":s["rule_version"],
            "active_sources":sorted(visible),"context":ctx,
            "pending":pending,"events":latest(db)[0]}
