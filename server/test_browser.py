"""Optional browser smoke test: pip install playwright; install Chromium."""
import tempfile, threading
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import app

with tempfile.TemporaryDirectory() as tmp:
    app.DB=Path(tmp)/"test.sqlite"
    app.PASSWORD="local-test-password-123"
    app.OPENAI_KEY="test"
    app.MODEL="mock"
    server=app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}"
    with sync_playwright() as p:
        import shutil
        import os
        executable=os.getenv("CHROMIUM_PATH")
        browser=p.chromium.launch(executable_path=executable,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(url); page.locator("#password").fill(app.PASSWORD)
        page.locator("#loginForm button").click()
        page.locator("#newBtn").click()
        page.locator("#name").fill("Website cửa hàng")
        page.locator("#goal").fill("Xây dựng website bán hàng với giỏ hàng.")
        page.locator("#createForm button.primary").click()
        page.locator("#projectTitle").wait_for()
        page.locator("#start").click()
        page.wait_for_function("document.querySelector('#status').textContent==='Chờ xử lý'")
        pid=app.all_projects()[0]["id"]
        app.run_one(pid,lambda p:({"summary":"Tạo giao diện cơ bản","next":"Kiểm tra giỏ hàng","done":False,"files":[{"path":"index.html","content":"<h1>Shop</h1>"}]},130))
        page.wait_for_function("document.querySelector('#stepCount').textContent==='1 / 6'",timeout=10000)
        page.locator("#pause").click()
        page.wait_for_function("document.querySelector('#status').textContent==='Tạm dừng'")
        assert page.locator("#code").text_content()=="<h1>Shop</h1>"
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path="/tmp/liencode-ui.png",full_page=True)
        browser.close()
    server.shutdown()
print("Mobile browser smoke test: PASS")
