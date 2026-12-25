"""Optional acceptance tests using Python Playwright and installed Chromium.
Set CHROMIUM_PATH to an installed executable. No external website is used.
Run: python tests/browser_smoke.py [--screenshots]
"""
from argparse import ArgumentParser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import subprocess
import threading
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
APP="/apps/formforge-studio/"
TYPES={".html":"text/html",".css":"text/css",".mjs":"text/javascript",".svg":"image/svg+xml"}
RUNTIME={"index.html","style.css","src/app.mjs","src/core.mjs","src/render.mjs","src/i18n.mjs","assets/favicon.svg","assets/icons.svg"}

class Static(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlsplit(self.path).path
        if not path.startswith(APP):return self.send_error(404)
        key=path[len(APP):] or 'index.html'
        if key not in RUNTIME:return self.send_error(404)
        target=ROOT/key;b=target.read_bytes()
        self.send_response(200);self.send_header("Content-Type",TYPES[target.suffix]+"; charset=utf-8");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def log_message(self,*_):pass

@contextmanager
def served():
    server=ThreadingHTTPServer(("127.0.0.1",0),Static);th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    try:yield f"http://127.0.0.1:{server.server_port}"+APP
    finally:server.shutdown();server.server_close();th.join(timeout=3)

def count(pg,n):expect(pg.locator(".tree-row")).to_have_count(n)
def order(pg):return pg.locator(".tree-row").evaluate_all("bs=>bs.map(x=>x.dataset.field)")
def check(pg):pg.locator("[data-ff-check]").click()
def status(pg,pattern):expect(pg.locator("[data-ff-status]")).to_contain_text(pattern)
def apply(pg):pg.locator("#apply").click()
def add(pg,type):pg.locator('.library-btn[data-type="'+type+'"]').click()
def select(pg,id):pg.locator('.tree-row[data-field="'+id+'"]').click()
def file(pg,name,data):pg.locator("#project-file").set_input_files({"name":name,"mimeType":"application/json","buffer":data})
def download(pg,ext):
    pg.locator("#export").click()
    with pg.expect_download() as e:pg.locator("#download-"+ext).click()
    d=e.value;assert d.failure() is None and d.suggested_filename.endswith("."+ext)
    return d.path().read_bytes()
def sample_values(pg):
    pg.locator('#ff-f1').fill('Synthetic desk')
    pg.locator('#ff-f2').fill('demo@example.test')
    pg.locator('#ff-f4').select_option('1')

def standalone(ctx,html,tmp):
    # The actual HTML bytes are downloaded by the app. Open as a standalone local file while offline.
    path=tmp/"exported.html";path.write_bytes(html)
    pg=ctx.new_page();err=[];remote=[]
    pg.on("pageerror",lambda e:err.append(str(e)))
    pg.on("console",lambda m:err.append(m.text) if m.type=="error" else None)
    pg.on("request",lambda r:remote.append(r.url) if urlsplit(r.url).scheme in ('http','https') else None)
    ctx.set_offline(True)
    try:
        pg.goto(path.as_uri());expect(pg.locator(".ff-title")).to_contain_text("<script>")
        assert pg.locator("[data-ff-root]").count()==1
        assert pg.locator("form").count()==0
        check(pg);status(pg,"Review fields:")
        sample_values(pg);pg.locator("#ff-f6").fill("99")
        pg.locator('input[name="ff-f7"]').nth(1).check();pg.locator("#ff-f8").check()
        check(pg);status(pg,"Review fields: 1")
        pg.locator("#ff-f6").fill("3");check(pg);status(pg,"Validation passed. Nothing was submitted.")
        pg.locator("[data-ff-clear]").click();status(pg,"Test input cleared.")
        expect(pg.locator("#ff-f1")).to_have_value("");assert not pg.locator("#ff-f8").is_checked()
        assert pg.evaluate("document.scripts.length")==1
        assert pg.evaluate("window.__ffInjected===undefined")
        assert not remote,remote;assert not err,err
    finally:ctx.set_offline(False);pg.close()

def flow(ctx,url,tmp,mobile,shots):
    pg=ctx.new_page();errors=[];remote=[]
    pg.on("pageerror",lambda e:errors.append(str(e)))
    pg.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    pg.on("request",lambda r:remote.append((r.method,r.url)) if urlsplit(r.url).scheme in ('http','https') and (urlsplit(r.url).netloc!=urlsplit(url).netloc or r.method not in ('GET','HEAD')) else None)
    pg.goto(url+"?lang=ru");count(pg,5)
    expect(pg.locator(".ff-title")).to_have_text("Бриф на новый проект")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    if shots:pg.screenshot(path=str(ROOT/"docs"/("mobile.png" if mobile else "desktop.png")),full_page=True,animations="disabled")
    if mobile:
        # Navigation stays available at narrow widths.
        pg.locator('[data-jump="structure-panel"]').tap()
        expect(pg.locator("#structure-panel")).to_be_in_viewport()
        pg.locator('[data-jump="inspector-panel"]').tap()
        expect(pg.locator("#inspector-panel")).to_be_in_viewport()
        if shots:pg.screenshot(path=str(ROOT/"docs"/"mobile-editor.png"),animations="disabled")
        pg.locator('[data-jump="preview-panel"]').tap()
    check(pg);status(pg,"Проверьте поля: 3")
    pg.locator("#ff-f1").fill("Fake project")
    pg.locator("#ff-f2").fill("bad-email")
    pg.locator("#ff-f4").select_option("2")
    check(pg);status(pg,"Проверьте поля: 1")
    pg.locator("#ff-f2").fill("demo@example.test");check(pg);status(pg,"Проверка пройдена")

    # Live field edit and invalid draft blocking actions until corrected.
    pg.locator("#prop-label").fill("Краткое название")
    expect(pg.locator('label[for="ff-f1"]')).to_contain_text("Краткое название")
    pg.locator("#prop-minLength").fill("5");pg.locator("#prop-maxLength").fill("3")
    assert pg.locator("#inspector-error").is_visible()
    pg.locator('.library-btn[data-type="number"]').click();count(pg,5)
    pg.locator("#prop-maxLength").fill("100");expect(pg.locator("#inspector-error")).to_be_hidden()
    apply(pg)
    pg.locator("#ff-f1").fill("abc");pg.locator("#ff-f2").fill("demo@example.test");pg.locator("#ff-f4").select_option("1")
    # Simulate ordinary keyboard entry to test native minlength (programmatic .fill is browser-dependent).
    pg.locator("#ff-f1").fill("");pg.locator("#ff-f1").press_sequentially("abc")
    check(pg);status(pg,"Проверьте поля: 1")

    # Add and configure 3 additional control types through the real editor.
    add(pg,"number");count(pg,6);pg.locator("#prop-label").fill("Количество")
    pg.locator("#prop-min").fill("1");pg.locator("#prop-max").fill("5");pg.locator("#prop-step").fill("1")
    pg.locator("#prop-required").check();apply(pg)
    add(pg,"radio");count(pg,7);pg.locator("#prop-label").fill("Вариант")
    pg.locator("#prop-options").fill("Первый\nВторой");pg.locator("#prop-required").check();apply(pg)
    add(pg,"checkbox");count(pg,8);pg.locator("#prop-label").fill("Демо-подтверждение");pg.locator("#prop-required").check();apply(pg)
    sample_values(pg);pg.locator("#ff-f6").fill("10");pg.locator('input[name="ff-f7"]').nth(0).check();pg.locator("#ff-f8").check()
    check(pg);status(pg,"Проверьте поля: 1")
    pg.locator("#ff-f6").fill("3");check(pg);status(pg,"Проверка пройдена")

    # Reordering and reversible changes (buttons work with touch).
    assert order(pg)==["f1","f2","f3","f4","f5","f6","f7","f8"]
    pg.locator("#up").click();assert order(pg)[-2:]==["f8","f7"]
    if not mobile:
        pg.locator("#field-list").evaluate("e => e.scrollTop=e.scrollHeight")
        pg.locator('.tree-row[data-field="f8"]').drag_to(pg.locator('.tree-row[data-field="f7"]'))
        assert order(pg)[-2:]==["f7","f8"]
    else:
        pg.locator("#down").tap();assert order(pg)[-2:]==["f7","f8"]
    pg.locator("#duplicate").click();count(pg,9)
    pg.locator("#remove").click();count(pg,8)
    pg.locator("#undo").click();count(pg,9)
    pg.locator("#redo").click();count(pg,8)
    # Live form language and theme; hostile user title remains plain text.
    pg.locator("#form-tab").click()
    title='<script>window.__ffInjected=1</script>'
    pg.locator("#prop-title").fill(title);expect(pg.locator(".ff-title")).to_have_text(title)
    assert pg.locator("#preview script").count()==0
    pg.locator("#prop-language").select_option("en")
    pg.locator('label[for="theme-midnight"]').click();expect(pg.locator(".ff-sheet")).to_have_class("ff-sheet ff-theme-midnight")
    apply(pg)
    pg.locator("#phone").click();expect(pg.locator(".mat-inner")).to_have_class("mat-inner phone")
    pg.locator("#wide").click()
    # User-entered test answers are absent from both file formats.
    sample_values(pg);pg.locator("#ff-f5").fill("ANSWER_PRIVATE_SAMPLE_432")
    json_bytes=download(pg,"json");parsed=json.loads(json_bytes)
    assert parsed["title"]==title and parsed["theme"]=="midnight" and parsed["language"]=="en"
    assert len(parsed["fields"])==8 and [f["id"] for f in parsed["fields"]]==order(pg)
    assert all("value" not in f and "answer" not in f for f in parsed["fields"])
    assert b"ANSWER_PRIVATE_SAMPLE_432" not in json_bytes
    expect(pg.locator("#ff-f5")).to_have_value("ANSWER_PRIVATE_SAMPLE_432")
    pg.locator("#ff-f5").fill("ANSWER_PRIVATE_SAMPLE_432")
    html=download(pg,"html");assert b"ANSWER_PRIVATE_SAMPLE_432" not in html and b"&lt;script&gt;" in html
    expect(pg.locator("#ff-f5")).to_have_value("ANSWER_PRIVATE_SAMPLE_432")
    standalone(ctx,html,tmp)

    # Real file chooser round-trip, followed by bounded invalid files that preserve the open project.
    with pg.expect_file_chooser() as picker:pg.locator("#import").click()
    picker.value.set_files({"name":"reopened.json","mimeType":"application/json","buffer":json_bytes})
    expect(pg.locator("#project-name")).to_have_text("reopened.json")
    expect(pg.locator(".ff-title")).to_have_text(title)
    for name,payload in [("bad.json",b"{"),("unsafe.json",json.dumps({**parsed,"answers":["not a project"]}).encode())]:
        file(pg,name,payload);expect(pg.locator("#dialog-title")).to_have_text("Не удалось открыть проект")
        pg.get_by_role("button",name="Понятно").click();expect(pg.locator("#project-name")).to_have_text("reopened.json")
    pg.locator("#lang").click();expect(pg.locator("html")).to_have_attribute("lang","en")
    expect(pg.locator(".ff-title")).to_have_text(title);expect(pg.get_by_role("button",name="Export",exact=True)).to_be_visible()
    pg.locator("#help").click();expect(pg.locator("#dialog-title")).to_have_text("Working with the mockup");pg.get_by_role("button",name="Got it").click()
    assert pg.evaluate("localStorage.length + sessionStorage.length")==0
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    assert not errors,errors;assert not remote,remote
    print(("mobile" if mobile else "desktop")+": actual validation / malformed draft / add & configure fields / reorder / undo-redo / theme / safe title / JSON import-export + standalone file:// offline / no upload or storage")
    pg.close()

def bounded_duplicate(browser,url):
    pg=browser.new_page(viewport={"width":1280,"height":850},locale="en-US")
    pg.goto(url+"?lang=en");count(pg,5)
    fields=[]
    for i in range(60):
        f={"id":f"f{i+1}","type":"radio","label":"Synthetic field","help":"","required":False,"width":"full","options":["я"*95+str(k) for k in range(32)]}
        candidate={"schema":"formforge.project.v1","title":"Bounded","description":"","language":"en","theme":"paper","fields":[*fields,f]}
        raw=(json.dumps(candidate,ensure_ascii=False,indent=2)+"\n").encode()
        if len(raw)>262144:break
        fields.append(f);last=raw
    assert 20<len(fields)<60
    file(pg,"large-design.json",last);count(pg,len(fields))
    pg.locator("#duplicate").click();expect(pg.locator("#toast")).to_contain_text("must not exceed 256 KiB");count(pg,len(fields))
    parsed=json.loads(download(pg,"json"));assert len(parsed["fields"])==len(fields)
    print("Duplication over the canonical JSON size limit is rejected atomically; remaining project still exports.")
    pg.close()

def portable_editor(browser,tmp):
    # Rebuild from source to a temporary file; do not rely on a pre-generated artifact.
    portable=tmp/"FormForge.html"
    subprocess.run(["node","tools/build-portable.mjs",str(portable)],cwd=ROOT,check=True)
    for lang in ["ru","en"]:
        ctx=browser.new_context(viewport={"width":320,"height":700},device_scale_factor=1,locale="ru-RU" if lang=="ru" else "en-US",is_mobile=True,has_touch=True,accept_downloads=True,reduced_motion="reduce")
        http_requests=[];errors=[]
        ctx.on("request",lambda r:http_requests.append(r.url) if urlsplit(r.url).scheme in ("http","https") else None)
        pg=ctx.new_page();pg.on("pageerror",lambda e:errors.append(str(e)));pg.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
        ctx.set_offline(True)
        try:
            pg.goto(portable.as_uri()+"?lang="+lang);count(pg,5)
            expect(pg.locator("html")).to_have_attribute("lang",lang)
            assert pg.locator("svg symbol#ff-icon-brand").count()==1
            assert pg.locator(".brand-mark use").get_attribute("href")=="#ff-icon-brand"
            assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            marker='Portable mockup </script> <img src=x>'
            data={"schema":"formforge.project.v1","title":marker,"description":"Fictional test","language":lang,"theme":"fern","fields":[
                {"id":"f1","type":"text","label":"Testing","help":"","placeholder":"Sample only","required":True,"width":"full","minLength":3},
                {"id":"f2","type":"checkbox","label":"Check this","help":"", "required":True,"width":"full"}
            ]}
            with pg.expect_file_chooser() as picker: pg.locator("#import").tap()
            picker.value.set_files({"name":"offline-project.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
            count(pg,2);expect(pg.locator(".ff-title")).to_have_text(marker)
            assert pg.locator("#preview img").count()==0
            pg.locator("#ff-f1").fill("PORTABLE_TEST_RESPONSE_73");pg.locator("#ff-f2").check()
            check(pg);status(pg,"Проверка пройдена" if lang=="ru" else "Validation passed")
            raw=download(pg,"json");assert json.loads(raw)==data and b"PORTABLE_TEST_RESPONSE_73" not in raw
            expect(pg.locator("#ff-f1")).to_have_value("PORTABLE_TEST_RESPONSE_73")
            exported=download(pg,"html");assert b"PORTABLE_TEST_RESPONSE_73" not in exported
            expect(pg.locator("#ff-f1")).to_have_value("PORTABLE_TEST_RESPONSE_73")
            nested=tmp/("portable-"+lang+"-mockup.html");nested.write_bytes(exported)
            mock=ctx.new_page();mock.on("pageerror",lambda e:errors.append(str(e)));mock.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
            mock.goto(nested.as_uri());expect(mock.locator(".ff-title")).to_have_text(marker)
            assert mock.locator("script").count()==1 and mock.locator("form").count()==0
            assert mock.locator("img").count()==0
            check(mock);status(mock,"Проверьте поля: 2" if lang=="ru" else "Review fields: 2")
            mock.locator("#ff-f1").fill("Test");mock.locator("#ff-f2").check();check(mock);status(mock,"Проверка пройдена" if lang=="ru" else "Validation passed")
            mock.locator("[data-ff-clear]").click();expect(mock.locator("#ff-f1")).to_have_value("")
            assert mock.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            assert not http_requests,http_requests;assert not errors,errors
            print(f"Portable file:// editor + real standalone export ({lang}, 320px touch), offline file picker, JSON/HTML download, nested CSP validation and zero HTTP requests OK")
        finally:ctx.close()

def main():
    parser=ArgumentParser();parser.add_argument("--screenshots",action="store_true");args=parser.parse_args()
    with served() as url,tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        launch={"args":["--disable-dev-shm-usage"]};binary=os.environ.get("CHROMIUM_PATH")
        if binary:launch["executable_path"]=binary
        browser=pw.chromium.launch(**launch)
        try:
            for name,w,h in [("desktop",1440,1000),("mobile",390,844)]:
                ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,locale="ru-RU",is_mobile=name=="mobile",has_touch=name=="mobile",accept_downloads=True,reduced_motion="reduce")
                try:flow(ctx,url,Path(tmp),name=="mobile",args.screenshots)
                finally:ctx.close()
            bounded_duplicate(browser,url)
            portable_editor(browser,Path(tmp))
            # Fresh English-language entry point and narrow mobile widths.
            for w in [320,360,600,768,1024,1440]:
                pg=browser.new_page(viewport={"width":w,"height":900},locale="en-US")
                pg.goto(url+"?lang=en");count(pg,5)
                expect(pg.locator(".ff-title")).to_have_text("New project brief")
                assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),w
                if args.screenshots and w==1440:pg.screenshot(path=str(ROOT/"docs"/"desktop-en.png"),full_page=True,animations="disabled")
                pg.close()
            print("English entry point at 320, 360, 600, 768, 1024 and 1440px: no horizontal overflow.")
        finally:browser.close()
if __name__=="__main__":main()
