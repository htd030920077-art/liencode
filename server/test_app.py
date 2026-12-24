import tempfile, unittest, time, threading, json
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen, Request
from urllib.error import HTTPError
import app

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); app.DB=Path(self.tmp.name)/"test.sqlite"
        self.p=app.new_project("Demo","Make a website",2)
    def tearDown(self): self.tmp.cleanup()
    def queue(self):
        p=app.load(self.p["id"]); p["status"]="queued"; app.save(p)
    def output(self, done=False):
        return {"summary":"Created file","next":"Review UI","done":done,"files":[{"path":"index.html","content":"<h1>Hello</h1>"}]},123
    def test_checkpoints_and_limit(self):
        self.queue(); app.run_one(self.p["id"], lambda p:self.output())
        p=app.load(self.p["id"]); self.assertEqual(p["steps"],1); self.assertEqual(p["status"],"queued")
        self.assertEqual(p["files"]["index.html"],"<h1>Hello</h1>")
        app.run_one(self.p["id"],lambda p:self.output())
        p=app.load(self.p["id"]); self.assertEqual(p["status"],"limit"); self.assertEqual(p["tokens"],246)
    def test_rate_limit(self):
        self.queue()
        def fail(p): raise app.RemoteError(429,"rate_limit_exceeded",120)
        app.run_one(self.p["id"],fail)
        p=app.load(self.p["id"]); self.assertEqual(p["status"],"retry"); self.assertGreaterEqual(p["retry_at"],time.time()+118)
        app.run_one(self.p["id"],lambda p:self.output())
        self.assertEqual(app.load(self.p["id"])["steps"],0)
    def test_quota(self):
        self.queue()
        def fail(p): raise app.RemoteError(429,"insufficient_quota")
        app.run_one(self.p["id"],fail)
        self.assertEqual(app.load(self.p["id"])["status"],"error")
    def test_invalid_path_atomic(self):
        self.queue()
        def change(p):
            out,t=self.output(); out["files"].append({"path":"../secret","content":"bad"}); return out,t
        app.run_one(self.p["id"],change)
        p=app.load(self.p["id"]); self.assertEqual(p["files"],{}); self.assertEqual(p["status"],"error")
    def test_pause_inflight(self):
        self.queue()
        def pause(p):
            q=app.load(p["id"]); self.assertTrue(q["inflight"]); q["status"]="paused"; app.save(q); return self.output()
        app.run_one(self.p["id"],pause)
        p=app.load(self.p["id"]); self.assertEqual(p["status"],"paused"); self.assertFalse(p["inflight"]); self.assertEqual(p["steps"],1)
    def test_publish_branch(self):
        p=self.p; p.update(repo="demo/repo",base="old",base_tree="tree",files={"a.txt":"hi"},changes=["a.txt"])
        with patch.object(app,"gh",side_effect=[{"sha":"newtree"},{"sha":"newcommit"},{}]) as mock:
            result=app.publish(p); self.assertTrue(result["branch"].startswith("liencode/"))
            self.assertEqual(mock.call_args_list[0].args[2]["base_tree"],"tree")
            self.assertEqual(mock.call_args_list[-1].args[1],"/git/refs")
            self.assertEqual(mock.call_args_list[-1].args[2]["sha"],"newcommit")
    def test_http(self):
        with patch.object(app,"PASSWORD","test-password-123456"):
            server=app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler); thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(url) as res:self.assertIn(b"LienCode",res.read())
                with self.assertRaises(HTTPError) as err:urlopen(url+"/api/projects")
                self.assertEqual(err.exception.code,401)
                with urlopen(Request(url+"/api/projects",headers={"Authorization":"Bearer test-password-123456"})) as r:
                    self.assertEqual(json.load(r)[0]["id"],self.p["id"])
            finally:server.shutdown();server.server_close();thread.join()
if __name__=="__main__": unittest.main()
