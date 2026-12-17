import json, subprocess, sys, tempfile, unittest
from pathlib import Path
from code_nexus.__main__ import index, impact

class NexusTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def put(self,file,text=""):
        path=self.root/file
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text)
    def edge(self,g,a,b,n):
        self.assertIn(dict(source=a,target=b,line=n),g["edges"])
    def test_import_evidence(self):
        self.put("pkg/__init__.py")
        self.put("pkg/database.py","class Store: pass\n")
        self.put("pkg/service.py","from . import database as db\nfrom pkg.database import Store\n")
        self.put("pkg/api/__init__.py")
        self.put("pkg/api/run.py","from ..service import db\n")
        self.put("test_service.py","import pkg.service as service\n")
        g=index(self.root)
        self.edge(g,"pkg/service.py","pkg/database.py",1)
        self.edge(g,"pkg/service.py","pkg/database.py",2)
        self.edge(g,"pkg/api/run.py","pkg/service.py",1)
        self.edge(g,"test_service.py","pkg/__init__.py",1)
        reached={row["file"]:row for row in impact(g,["pkg/database.py"])}
        self.assertEqual(reached["test_service.py"]["distance"],2)
        self.assertTrue(reached["test_service.py"]["test_candidate"])
        self.assertEqual(reached["test_service.py"]["via"],"pkg/service.py")
        self.assertEqual(next(n for n in g["nodes"] if n["file"]=="pkg/database.py")["symbols"][0]["name"],"Store")
    def test_cycle_determinism_and_disconnected(self):
        self.put("a.py","import b")
        self.put("b.py","import a")
        self.put("c.py","import a")
        self.put("offline.py")
        self.assertEqual(index(self.root),index(self.root))
        self.assertEqual([x["file"] for x in impact(index(self.root),["a.py"])],["b.py","c.py"])
    def test_parse_errors_and_external_import(self):
        self.put("bad.py","def x(\n")
        self.put("fine.py","import example_external\nraise RuntimeError('not executed')")
        g=index(self.root)
        self.assertEqual(g["diagnostics"][0]["kind"],"SyntaxError")
        self.assertEqual(g["unresolved"][0]["module"],"example_external")
        self.assertEqual(len(g["nodes"]),1)
    def test_shadowed_descendant_rejected(self):
        self.put("pkg.py")
        self.put("pkg/child.py")
        with self.assertRaisesRegex(ValueError,"shadows"):
            index(self.root)
    def test_symlinks_and_default_exclusions(self):
        self.put("safe.py")
        self.put(".git/hidden.py")
        with tempfile.TemporaryDirectory() as extra:
            target=Path(extra)/"outside.py"
            target.write_text("class NeverIndex: pass")
            try:
                (self.root/"link.py").symlink_to(target)
                (self.root/"external").symlink_to(extra,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("symlinks unavailable")
            g=index(self.root)
        self.assertEqual([n["file"] for n in g["nodes"]],["safe.py"])
    def test_cli_json_and_invalid_change(self):
        self.put("a.py","async def f(): pass")
        prefix=[sys.executable,"-m","code_nexus",str(self.root)]
        r=subprocess.run(prefix,capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(r.stdout)["schema_version"],1)
        self.assertNotIn(str(self.root),r.stdout)
        r=subprocess.run(prefix+["--changed","missing.py"],capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertNotIn("Traceback",r.stderr)
if __name__=="__main__":
    unittest.main()
