"""Fictional CLI acceptance examples, not evidence of real preference wins."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class PreferenceTest(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory(prefix="Chiron workshop ")
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        self.a=self.root/"public course"
        self.b=self.root/"private exhibit"
        self.catalog=[
            {"id":q,"a":"Option A "+q,"b":"Option B "+q}
            for q in ("shown","weak","probe","target","manual")
        ]
        table=lambda weak,probe,target: dict(shown="A",weak=weak,probe=probe,target=target,manual="A")
        self.hy={"infoA":table("A","A","A"),"infoB":table("A","A","A"),
                 "styleA":table("A","B","B"),"styleB":table("B","B","B")}
        for proj,ws in (("workshop",self.a),("exhibit",self.b)):
            self.call("init",self.doc(proj,self.config(proj)),ws)

    def config(self,proj):
        return {"schema":"chiron.profile.v1","project":proj,"catalog":self.catalog,
                "hypotheses":self.hy,"exceptions":["manual"]}

    def doc(self,name,data):
        p=self.root/(name+".json")
        p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        return p

    def call(self,*args,rc=0):
        p=subprocess.run([sys.executable,"-B","-S","-m","chiron_preferences",*map(str,args)],
                         cwd=ROOT,capture_output=True)
        self.assertEqual(p.returncode,rc,(args,p.stdout,p.stderr))
        if rc==0:
            return json.loads(p.stdout)
        self.assertEqual(p.stdout,b"")

    def ingest(self,name="e1",q="shown",answer="A",context=None,authorized=True,rc=0):
        d={"schema":"chiron.demo.v1","project":"workshop","question":q,"source":name,
           "answer":answer,"authorized":authorized,"context":context}
        return self.call("ingest",self.a,"workshop",self.doc(name,d),rc=rc)

    def ask(self,context="newspaper",task="target",exception=False):
        return self.call("advise",self.a,"workshop",self.doc("case",{"schema":"chiron.case.v1",
                         "project":"workshop","task":task,"context":context,"exception":exception}))

    def answer(self,r,q,val,scope="context",rc=0):
        return self.call("answer",self.a,"workshop",r,q,val,"--scope",scope,rc=rc)

    def test_one_question_context_conflict_withdraw_and_restore(self):
        self.assertEqual(self.ingest()["status"],"INGESTED")
        self.assertEqual(self.ingest()["status"],"UNCHANGED")
        self.ingest(name="not-allowed",authorized=False,rc=2)
        q=self.ask()
        self.assertEqual((q["status"],q["question"],q["remaining_budget_if_asked"]),("ASK","probe",0))
        self.assertEqual(self.ask()["request"],q["request"])
        self.assertTrue(self.ask()["reused"])
        self.answer(q["request"],"weak","A",rc=2)
        chosen=self.answer(q["request"],"probe","A")
        self.assertEqual((chosen["status"],chosen["choice"]),("SUGGEST","A"))
        original=chosen["recorded_source"]
        self.assertEqual(self.call("source",self.a,"workshop",original,"--context","newspaper")["source"]["context"],"newspaper")
        self.call("source",self.a,"workshop",original,rc=2)
        self.call("source",self.a,"workshop",original,"--context","poster",rc=2)
        self.call("withdraw",self.a,"workshop",original,"--context","poster",rc=2)
        self.assertNotIn(original,self.call("status",self.a,"workshop")["active_sources"])
        self.assertIn(original,self.call("status",self.a,"workshop","--context","newspaper")["active_sources"])
        self.answer(q["request"],"probe","A",rc=2)
        other=self.ask(context="poster")
        self.assertEqual((other["status"],other["question"]),("ASK","probe"))
        self.call("source",self.b,"workshop",original,rc=2)
        self.call("source",self.b,"exhibit",original,rc=2)
        self.ingest(name="disagreement",q="probe",answer="B",context="newspaper")
        self.answer(other["request"],"probe","B",rc=2)
        self.assertEqual(self.ask()["reason"],"conflict_or_unmodeled")
        self.call("withdraw",self.a,"workshop","disagreement","--context","newspaper")
        self.assertEqual(self.ask()["status"],"SUGGEST")
        self.call("withdraw",self.a,"workshop",original,"--context","newspaper")
        self.call("source",self.a,"workshop",original,rc=2)
        follow=self.ask()
        self.assertNotEqual(follow.get("question"),"probe")
        if follow["status"]=="ASK":
            boundary=self.answer(follow["request"],follow["question"],"BOTH")
            self.assertEqual((boundary["status"],boundary["reason"]),("HUMAN","nonbinary_response"))
        self.assertEqual(self.ask(task="manual")["reason"],"exception")
        self.assertEqual(self.ask(exception=True)["reason"],"exception")
        before=self.call("status",self.a,"workshop")
        self.assertEqual(self.call("verify",self.a,"workshop")["status"],"VERIFIED")
        package=self.root/"private archive"
        self.call("freeze",self.a,"workshop",package)
        restore=self.root/"independent restore"
        self.call("restore",package,"exhibit",restore,rc=2)
        self.assertFalse(restore.exists())
        self.call("restore",package,"workshop",restore)
        self.assertEqual(self.call("status",restore,"workshop"),before)
        self.call("restore",package,"workshop",restore,rc=2)
        (package/"SHA256").write_text("0"*64+"\n")
        self.call("restore",package,"workshop",self.root/"invalid",rc=2)

    def test_no_automatic_probe_without_effective_binary_evidence(self):
        def human(ctx):
            result=self.ask(context=ctx)
            self.assertEqual((result["status"],result["reason"]),("HUMAN","insufficient_evidence"))
            self.assertNotIn("question",result)
        human("newspaper")
        self.ingest(name="hard",q="manual",answer="A")
        self.ingest(name="tie",q="shown",answer="BOTH")
        human("newspaper")
        self.ingest(name="scoped",q="shown",answer="A",context="poster")
        human("newspaper")
        self.assertEqual(self.ask(context="poster")["question"],"probe")
        self.call("withdraw",self.a,"workshop","scoped","--context","poster")
        human("poster")
        self.assertEqual(self.call("verify",self.a,"workshop")["status"],"VERIFIED")

    def test_uncertain_context_guards_and_duplicate_pairs(self):
        self.ingest()
        q=self.ask(context=None)
        self.answer(q["request"],q["question"],"A",rc=2)
        result=self.answer(q["request"],q["question"],"UNCERTAIN",scope="project")
        self.assertEqual(result["reason"],"nonbinary_response")
        self.ingest(name="target-neither",q="target",answer="NEITHER")
        self.assertEqual(self.ask()["reason"],"nonbinary_target")
        table={h:{**row,"dupe":"A"} for h,row in self.hy.items()}
        p={**self.config("dupes"),"catalog":[*self.catalog,
                    {"id":"dupe","a":"Option B probe","b":"  Option A probe  "}],"hypotheses":table}
        self.call("init",self.doc("duplicates",p),self.root/"bad profile",rc=2)
        self.assertFalse((self.root/"bad profile").exists())
        with sqlite3.connect(self.a/"chiron.sqlite") as db:
            db.execute("UPDATE workspace SET state=?",(b"{}\n",))
        self.call("verify",self.a,"workshop",rc=2)


if __name__=="__main__":
    unittest.main()
