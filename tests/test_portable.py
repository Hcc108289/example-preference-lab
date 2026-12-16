"""Verify actual installed CLI with invented document comparisons only."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Portable(unittest.TestCase):
    def cmd(self,*args,rc=0):
        p=subprocess.run([sys.executable,"-B",*map(str,args)],cwd=ROOT,
                         capture_output=True,timeout=30,check=False)
        self.assertEqual(p.returncode,rc,p.stderr.decode(errors="replace"))
        return p.stdout

    def test_installed_withdraw_and_restart(self):
        with TemporaryDirectory(prefix="fictional review 中文 ") as td:
            p=Path(td); app0=p/"build.pyz";app1=p/"repeat.pyz"; install=p/"local app"
            t=ROOT/"tools/portable.py"
            dg=self.cmd(t,"build",ROOT,app0).decode().strip()
            self.assertEqual(dg,self.cmd(t,"build",ROOT,app1).decode().strip())
            self.assertEqual(app0.read_bytes(),app1.read_bytes())
            self.cmd(t,"install",app0,"0"*64,install,rc=2)
            self.assertFalse(install.exists())
            self.cmd(t,"install",app0,dg,install)
            self.cmd(t,"install",app0,dg,install,rc=2)
            app=install/"Chiron.pyz"
            self.assertEqual(sha256(app.read_bytes()).hexdigest(),dg)
            def write(name,content):
                f=p/(name+".json");f.write_text(json.dumps(content),encoding="utf-8");return f
            project="fictional"
            profile=write("profile",{"schema":"chiron.profile.v1","project":project,
                         "catalog":[{"id":"seed","a":"signal first","b":"example first"},
                                    {"id":"task","a":"data first","b":"question first"},
                                    {"id":"bridge","a":"short heading","b":"long heading"}],
                         "hypotheses":{"h1":{"seed":"A","task":"A","bridge":"A"},"h2":{"seed":"B","task":"B","bridge":"B"}},
                         "exceptions":[]})
            case=write("case",{"schema":"chiron.case.v1","project":project,"task":"task",
                                "context":None,"exception":False})
            demo=write("demo",{"schema":"chiron.demo.v1","project":project,"question":"seed",
                     "source":"fixture","authorized":True,"context":None,"answer":"A"})
            ws=p/"private lab"; restored=p/"restored lab"; snap=p/"private snapshot"
            def call(*args,rc=0):
                raw=self.cmd(app,*args,rc=rc)
                return json.loads(raw) if rc==0 else None
            call("init",profile,ws)
            self.assertEqual(call("advise",ws,project,case)["status"],"HUMAN")
            call("ingest",ws,project,demo)
            self.assertEqual(call("advise",ws,project,case)["status"],"SUGGEST")
            call("advise",ws,"other",case,rc=2)
            call("withdraw",ws,project,"fixture")
            self.assertEqual(call("advise",ws,project,case)["status"],"HUMAN")
            call("freeze",ws,project,snap)
            call("restore",snap,"other",restored,rc=2)
            self.assertFalse(restored.exists())
            call("restore",snap,project,restored)
            self.assertEqual(call("advise",restored,project,case),call("advise",ws,project,case))
            call("verify",restored,project)


if __name__=="__main__":
    unittest.main()
