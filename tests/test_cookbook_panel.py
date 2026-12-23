"""Exercise the actual HTTP panel and per-user cookbook across fresh installs."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,tempfile,unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=r"""
import contextlib,hashlib,http.client,json,os,socket,sys,threading
from pathlib import Path
from unittest.mock import patch
from http.server import HTTPServer
from types import SimpleNamespace
from runtime5.cookbook_provider import provider_title
root=Path.cwd()
store=Path(os.environ["SIRIUS_COOKBOOK_DIR"])/"recipes.json"
mode=sys.argv[1]
sys.argv=[str(root/"start_updated_beta.py")]
marker="SIRIUS-PRIVATE-TEST-MARKER-9342"
graphs=[root/"autosave_kg.json",root/"autosave_kg_en.json"]
before=[p.read_bytes() for p in graphs]
original=socket.socket.connect
def local(s,address):
    assert address[0] in ("127.0.0.1","::1","localhost"),address
    return original(s,address)
socket.socket.connect=local
with (root/"cookbook-runtime.log").open("w",encoding="utf-8") as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
    import sirius_orchestrator as orch
    orch.HTTPServer=lambda address,handler:HTTPServer(("127.0.0.1",0),handler)
    orch.shutdown_requested.clear()
    app=orch.SiriusOrchestrator();orch.sirius=app
    assert app.gama_bridge is None
    worker=threading.Thread(target=app.run);worker.start()
    token="cookbook-test-native-token"
    def post(path,payload,auth=True):
        c=http.client.HTTPConnection("127.0.0.1",orch.httpd_server.server_port,timeout=25)
        headers={"Content-Type":"application/json"}
        if auth:headers["X-Sirius-Token"]=token
        try:
            c.request("POST",path,body=json.dumps(payload,ensure_ascii=False).encode(),headers=headers)
            r=c.getresponse();raw=r.read()
            if r.status!=200:return r.status,{}
            data=json.loads(raw)
            return r.status,data["dispatcher_result"]["data"]
        finally:c.close()
    def cb(action,lang="SK",payload=None,auth=True):
        return post("/cookbook",{"action":action,"language":lang,"payload":payload or {}},auth)
    def ask(text,lang="SK"):
        return post("/",{"text":text,"language":lang,"module":"none"})[1]
    fixture={"language":"SK","title":"Súkromný skúšobný šalát","aliases":["Private test salad","skusobny salat"],
             "ingredients":["250 g test","½ lyžice"],"steps":["<img src=x onerror=alert(1)>","Premiešaj."],
             "notes":marker+" [ÁNO/NIE]  2½"}
    calls=[]
    class Reply:
        status_code=200
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def iter_content(self,**kwargs):
            yield json.dumps({"parse":{"title":"Cookbook:Sample Food","revid":42,
              "text":"<h2>Ingredients</h2><ul><li>100 g fixture</li></ul><h2>Procedure</h2><ol><li>Mix.</li><li>Serve.</li></ol>"}}).encode()
    def fake_get(url,**kwargs):
        calls.append(url);assert "en.wikibooks.org" in url and "Sample+Food" in url and marker not in url
        assert kwargs["allow_redirects"] is False
        return Reply()
    try:
        with patch.object(orch.webview,"token",token,create=True),patch("requests.get",side_effect=fake_get):
            assert cb("list",auth=False)[0]==403
            if mode=="save":
                assert not store.exists()
                # Draft/decline and replay cannot write.
                _,draft=cb("draft",payload=fixture);cid=draft["cookbook_confirmation"]["id"]
                assert not store.exists()
                assert cb("confirm",payload={"id":cid,"choice":"no"})[1]["status"]=="CANCELLED"
                assert cb("confirm",payload={"id":cid,"choice":"yes"})[1]["status"]=="EXPIRED"
                _,draft=cb("draft",payload=fixture);cid=draft["cookbook_confirmation"]["id"]
                assert cb("confirm",payload={"id":cid,"choice":"yes"},auth=False)[0]==403
                assert not store.exists()
                _,saved=cb("confirm",payload={"id":cid,"choice":"yes"})
                assert saved["private_cookbook"] and saved["recipe"]["notes"]==fixture["notes"] and store.exists()
                expected=store.read_bytes()
                direct=ask("Ako pripraviť skusobny salat?")
                assert direct["private_cookbook"] and direct["recipe"]["ingredients"]==fixture["ingredients"],direct
                assert ask("Ako ho pripraviť?")["recipe"]["notes"]==fixture["notes"]
                en=ask("Recipe for private test salad","EN")
                assert en["cookbook_confirmation"]["kind"]=="language"
                assert cb("confirm","EN",{"id":en["cookbook_confirmation"]["id"],"choice":"yes"})[1]["recipe"]["language"]=="SK"
                assert cb("lookup",payload={"title":"secret missing dish"})[1]["status"]=="NOT_FOUND"
                assert calls==[]
                # Separate public lookup, then separate saving.
                _,pending=cb("public_search","EN",{"title":"Sample Food"})
                assert pending["cookbook_confirmation"]["kind"]=="search" and calls==[]
                i=pending["cookbook_confirmation"]["id"]
                _,retrieved=cb("confirm","EN",{"id":i,"choice":"yes"})
                assert len(calls)==1 and retrieved["cookbook_confirmation"]["kind"]=="save",retrieved
                assert store.read_bytes()==expected
                assert cb("confirm","EN",{"id":retrieved["cookbook_confirmation"]["id"],"choice":"yes"})[1]["status"]=="OK"
                assert len(json.loads(store.read_bytes())["recipes"])==2
            else:
                assert store.exists()
                direct=ask("Ako pripraviť skusobny salat?")
                assert direct["private_cookbook"] and direct["recipe"]["notes"]==fixture["notes"]
                en=ask("Recipe for Sample Food","EN")
                assert en["recipe"]["source"]["revision"]==42 and en["recipe"]["language"]=="EN"
                assert calls==[]
            assert [p.read_bytes() for p in graphs]==before
    finally:
        orch.shutdown_requested.set();worker.join(timeout=20);orch.httpd_server.shutdown();orch.httpd_server.server_close()
        assert not worker.is_alive()
assert marker not in (root/"cookbook-runtime.log").read_text(encoding="utf-8")
for q in (root/"private-data").rglob("*"):
    if q.is_file():assert marker.encode() not in q.read_bytes(),q
print("PRIVATE_PANEL_OK",mode)
"""


class CookbookPanelTests(unittest.TestCase):
    def test_native_panel_restart_and_new_install_without_data_loss(self):
        manifest=json.loads((ROOT/"MANIFEST-SHA256.json").read_bytes())
        with tempfile.TemporaryDirectory(prefix="sirius-cookbook-panel-") as tmp:
            root=Path(tmp);store=root/"per-user-cookbook"
            for mode in ("save","replacement"):
                app=root/mode;app.mkdir()
                for rel in manifest:
                    dst=app/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,dst)
                env=dict(os.environ,SIRIUS_DATA_DIR=str(app/"private-data"),SIRIUS_BETA_PAIRING_FILE=str(app/"private-data"/"not-configured.json"),SIRIUS_COOKBOOK_DIR=str(store),SIRIUS_AUTONOMY_SCAN_ROOT=str(app/"private-data"),PYTHONDONTWRITEBYTECODE="1")
                result=subprocess.run([sys.executable,"-B","-X","utf8","-c",SCRIPT,mode],cwd=app,env=env,capture_output=True,text=True,encoding="utf-8",timeout=90)
                self.assertEqual(result.returncode,0,result.stderr[-5000:])
                self.assertIn("PRIVATE_PANEL_OK "+mode,result.stdout)
                self.assertFalse((app/"recipes.json").exists())
                self.assertTrue((store/"recipes.json").exists())
        self.assertNotIn("recipes.json",manifest)
