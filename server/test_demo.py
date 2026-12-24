import unittest,tempfile,threading,time
from unittest.mock import patch
from pathlib import Path
import app
class Demo(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d, patch.object(app,"DB",Path(d)/"demo.db"), patch.object(app,"PG",""), patch.object(app,"DEMO",True), patch.object(app,"remote",side_effect=AssertionError) as network:
            p=app.new_project("Test","Trial",1)
            p["status"]="queued";app.save(p);app.run_one(p["id"])
            p=app.load(p["id"]);self.assertEqual(p["status"],"limit")
            p.update(status="queued",limit=6);app.save(p);app.run_one(p["id"])
            q=app.load(p["id"])
            self.assertEqual((q["status"],q["tokens"],len(q["files"])),("done",0,2))
            network.assert_not_called()
