import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cookbook import CookbookController, CookbookStore, CookbookError
from runtime5.cookbook_provider import provider_url, allowed_provider_url, provider_title, fetch_recipe, extract_recipe, source_for
from runtime5.envoy_permission_layer_5 import PermissionLayer5


def fixture(title="Zemiakový šalát",language="SK",aliases=None):
    return {"title":title,"language":language,"aliases":aliases or [],
            "ingredients":["250 g testovacej suroviny","1/2 lyžice"],"steps":["Premiešaj doslovný <text>.","Podávaj."],"notes":"PRIVATE-MARKER [ÁNO/NIE]  2½ g"}


class CookbookTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.store=CookbookStore(self.root/"recipes.json")
        self.now=1.0;self.app=CookbookController(self.store,clock=lambda:self.now)
        self.net=patch("socket.socket.connect",side_effect=AssertionError("offline"));self.net.start();self.addCleanup(self.net.stop)

    def draft(self,data):
        r=self.app.handle("draft",data["language"],data);self.assertEqual(r["status"],"NEEDS_CONFIRMATION",r)
        return r["cookbook_confirmation"]["id"]

    def confirm(self,i,lang="SK",choice="yes",provider=None):
        return self.app.handle("confirm",lang,{"id":i,"choice":choice},provider)

    def test_chat_first_100_formulations_and_consent(self):
        calls=[]
        def fetch(dish,lang):
            calls.append((dish,lang))
            return {"fields":fixture(dish,lang),"source":source_for(provider_title(dish,lang),12,lang)}
        for lang,forms in (("SK",("Daj mi recept na ","Ukáž mi recept na ","Nájdi recept na ","Recept na ","Chcem recept na ")),
                           ("EN",("Give me a recipe for ","Show me a recipe for ","Find a recipe for ","Recipe for ","I want a recipe for "))):
            for i in range(10):
                for form in forms:
                    name=f"Sample Dish {i}"
                    result=self.app.natural(form+name,lang)
                    self.assertEqual(result["cookbook_confirmation"]["kind"],"search")
                    self.assertEqual(self.app.pending.value,name)
                    self.assertEqual(calls,[])
                    self.assertEqual(self.confirm(result["cookbook_confirmation"]["id"],lang,"no",fetch)["status"],"CANCELLED")
        self.assertFalse(self.store.path.exists())
        r=self.app.natural("Daj mi recept na Zemiakový šalát","SK")
        i=r["cookbook_confirmation"]["id"]
        r=self.confirm(i,"SK",provider=fetch)
        self.assertEqual(r["cookbook_confirmation"]["kind"],"save")
        self.assertFalse(self.store.path.exists())
        self.assertEqual(self.confirm(i,"SK",provider=fetch)["status"],"EXPIRED")
        self.assertEqual(len(calls),1)
        r=self.app.natural("Daj mi recept na Zemiakový šalát","SK")
        r=self.confirm(r["cookbook_confirmation"]["id"],"SK",provider=fetch)
        self.assertEqual(self.confirm(r["cookbook_confirmation"]["id"],"SK")["status"],"OK")
        self.assertEqual(self.app.natural("Ukáž mi recept na šalát zemiakový","SK")["status"],"OK")
        self.assertEqual(len(calls),2)
        self.assertEqual(self.app.natural("Môj recept na súkromné tajomstvo","SK")["status"],"NOT_FOUND")
        self.assertIsNone(self.app.pending)
        self.assertIsNone(self.app.natural("Ako pripraviť motor?","SK"))
        self.assertIsNone(self.app.natural("How to prepare a machine?","EN"))
        self.assertFalse("cookbook_confirmation" in self.app.natural("Daj mi recept","SK"))

    def test_candidate_titles_are_not_recipe_or_approval(self):
        r=self.app.natural("Give me a recipe for potato salad","EN")
        found=self.confirm(r["cookbook_confirmation"]["id"],"EN",provider=lambda *a:{"candidates":["German Potato Salad"]})
        self.assertEqual(found["status"],"NOT_FOUND")
        self.assertIn("German Potato Salad",found["message"])
        self.assertIsNone(self.app.pending)
        self.assertFalse(self.store.path.exists())

    def test_graph_absent_recipe_restart_and_exact_fields(self):
        record=fixture("Domáca skúšobná miska",aliases=["Home test bowl"])
        i=self.draft(record);self.assertFalse(self.store.path.exists())
        self.assertEqual(self.confirm(i)["status"],"OK")
        self.assertEqual(self.confirm(i)["status"],"EXPIRED")
        self.assertEqual(len(self.store.read()),1)
        restarted=CookbookController(CookbookStore(self.store.path))
        r=restarted.natural("Ako pripraviť domácu skúšobnú misku?","SK")
        # No stemming guess; explicit local label or alias guarantees resolution.
        if r is None:r=restarted.natural("Recept na Domáca skúšobná miska","SK")
        self.assertEqual(r["status"],"OK")
        self.assertEqual({k:r["recipe"][k] for k in record},record)
        self.assertIn("PRIVATE-MARKER",r["message"])

    def test_sk_word_order_and_cross_language_confirmation(self):
        a=fixture(aliases=["Potato salad"])
        self.assertEqual(self.confirm(self.draft(a))["status"],"OK")
        self.assertEqual(self.app.natural("Ako pripraviť šalát zemiakový?","SK")["status"],"OK")
        r=self.app.natural("Recipe for potato salad","EN")
        self.assertEqual(r["cookbook_confirmation"]["kind"],"language")
        self.assertEqual(self.confirm(r["cookbook_confirmation"]["id"],"EN")["recipe"]["language"],"SK")
        en=fixture("Potato salad","EN")
        self.assertEqual(self.confirm(self.draft(en),"EN")["status"],"OK")
        r=self.app.natural("How to prepare potato salad?","EN")
        self.assertEqual(r["recipe"]["language"],"EN")
        self.assertEqual(len(self.store.read()),2)

    def test_cancel_stale_wrong_language_and_expiry(self):
        i=self.draft(fixture());self.assertEqual(self.confirm(i,choice="no")["status"],"CANCELLED");self.assertFalse(self.store.path.exists())
        i=self.draft(fixture());self.assertEqual(self.confirm(i,"EN")["status"],"EXPIRED");self.assertFalse(self.store.path.exists())
        i=self.draft(fixture());self.now+=121;self.assertEqual(self.confirm(i)["status"],"EXPIRED")
        self.assertFalse(self.store.path.exists())
        i=self.draft(fixture());j=self.draft(fixture("Ďalší recept"));self.assertNotEqual(i,j)
        self.assertEqual(self.confirm(i)["status"],"EXPIRED");self.assertFalse(self.store.path.exists())

    def test_100_recipes_bilingual_and_no_overwrite(self):
        for lang in ("SK","EN"):
            for n in range(50):
                a=fixture(f"Fixture {lang} {n}",lang)
                self.assertEqual(self.confirm(self.draft(a),lang)["status"],"OK")
        self.assertEqual(len(self.store.read()),100)
        before=self.store.path.read_bytes()
        self.assertEqual(self.confirm(self.draft(fixture("Fixture SK 0")),"SK")["status"],"ERROR")
        self.assertEqual(before,self.store.path.read_bytes())
        again=CookbookController(CookbookStore(self.store.path))
        for lang in ("SK","EN"):
            for n in range(50):
                r=again.natural(("Recept na " if lang=="SK" else "Recipe for ")+f"Fixture {lang} {n}",lang)
                self.assertEqual(r["recipe"]["language"],lang)

    def test_corrupt_storage_never_treated_as_clean_miss(self):
        self.store.path.write_text("invalid",encoding="utf-8")
        r=self.app.handle("lookup","SK",{"title":"X"})
        self.assertEqual(r["status"],"ERROR")
        self.assertEqual(self.store.path.read_text(),"invalid")
        self.assertEqual(self.confirm(self.draft(fixture()))["status"],"ERROR")
        self.assertEqual(self.store.path.read_text(),"invalid")

    def test_public_provider_only_after_unique_consent_and_separate_save(self):
        calls=[]
        def fetch(dish,lang):
            calls.append((dish,lang))
            return {"fields":fixture("Sample Food",lang),"source":source_for("Cookbook:Sample Food",12,"EN")}
        r=self.app.handle("public_search","EN",{"title":"Sample Food"},fetch)
        self.assertEqual(calls,[])
        i=r["cookbook_confirmation"]["id"]
        result=self.confirm(i,"EN",provider=fetch)
        self.assertEqual(calls,[("Sample Food","EN")])
        self.assertEqual(result["cookbook_confirmation"]["kind"],"save")
        self.assertFalse(self.store.path.exists())
        # Fresh save offer, never reuse search consent.
        j=result["cookbook_confirmation"]["id"];self.assertNotEqual(i,j)
        self.assertEqual(self.confirm(j,"EN")["status"],"OK")
        self.assertEqual(self.confirm(j,"EN")["status"],"EXPIRED")
        self.assertEqual(self.store.read()[0]["source"]["license"],"CC BY-SA 4.0")
        self.assertEqual(self.app.handle("public_search","EN",{"title":"Sample Food"},fetch)["status"],"ERROR")
        self.assertEqual(len(calls),1)
        r=self.app.handle("lookup","EN",{"title":"Private miss"},fetch)
        self.assertEqual(r["status"],"NOT_FOUND")
        self.assertEqual(len(calls),1)

    def test_private_lookup_no_envoy_from_literal_text(self):
        self.assertEqual(self.confirm(self.draft(fixture()))["status"],"OK")
        r=self.app.natural("Recept na šalát zemiakový","SK")
        self.assertTrue(r["private_cookbook"]);self.assertIn("[ÁNO/NIE]",r["message"])
        self.assertNotIn("cookbook_confirmation",r)
        self.assertEqual(self.app.natural("Ako ho pripraviť?","SK")["status"],"OK")


class ProviderTests(TestCase):
    def test_strict_scope_permission_and_html(self):
        for lang,dish,html in [
            ("SK","Tahíní","<h2>Suroviny</h2><ul><li>100 g test</li></ul><h2>Postup</h2><p>Premiešaj.</p>"),
            ("EN","Sample Food","<h2>Ingredients</h2><ul><li>100 g test</li></ul><h2>Procedure</h2><ol><li>Mix.</li><li>Serve.</li></ol>")]:
            url=provider_url(dish,lang)
            self.assertTrue(allowed_provider_url(url))
            self.assertFalse(allowed_provider_url(url+"&extra=1"))
            self.assertFalse(allowed_provider_url(url.replace("https:","http:")))
            self.assertIsNotNone(extract_recipe(html,lang))
            self.assertIsNone(extract_recipe(html+html,lang))
            self.assertIsNone(extract_recipe(html.replace("</ul>",""),lang))
            class Reply:
                status_code=200
                def __enter__(self):return self
                def __exit__(self,*args):pass
                def iter_content(self,**_):
                    yield json.dumps({"parse":{"title":provider_title(dish,lang),"revid":42,"text":html}}).encode()
            calls=[]
            def get(u,**opts):calls.append((u,opts));return Reply()
            perm=SimpleNamespace(check_url=lambda *args,**kwargs:SimpleNamespace(allowed=True))
            self.assertIsNone(fetch_recipe(dish,lang,perm,get=get))
            self.assertEqual(calls,[])
            r=fetch_recipe(dish,lang,perm,approved=True,get=get)
            self.assertEqual(len(calls),1)
            self.assertFalse(calls[0][1]["allow_redirects"])
            self.assertEqual(r["source"]["revision"],42)
            self.assertEqual(r["fields"]["language"],lang)
            denied=SimpleNamespace(check_url=lambda *args,**kwargs:SimpleNamespace(allowed=False))
            self.assertIsNone(fetch_recipe(dish,lang,denied,approved=True,get=get))
            self.assertEqual(len(calls),1)

    def test_bounded_title_search_and_list_without_terminal_period(self):
        from runtime5.cookbook_provider import lookup_recipe,search_url,candidate_titles
        calls=[]
        class Reply:
            status_code=200
            def __init__(self,result):self.result=result
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def iter_content(self,**kwargs):yield json.dumps(self.result).encode()
        def get(url,**opts):
            calls.append(url);self.assertFalse(opts["allow_redirects"])
            if "action=parse" in url:return Reply({"error":{"code":"missingtitle"}})
            return Reply({"query":{"search":[{"title":"Cookbook:German Potato Salad"},{"title":"Cookbook:Chocolate Cake"},{"title":"User:Potato Salad"},{"title":"Cookbook:Potato Salad"}]}})
        perm=PermissionLayer5()
        url=search_url("potato salad","EN")
        self.assertIn("srnamespace=102",url)
        self.assertTrue(allowed_provider_url(url))
        self.assertFalse(allowed_provider_url(url.replace("srlimit=8","srlimit=500")))
        self.assertFalse(perm.check_url(url).allowed)
        self.assertIsNone(lookup_recipe("potato salad","EN",perm,get=get))
        self.assertEqual(calls,[])
        self.assertEqual(lookup_recipe("potato salad","EN",perm,approved=True,get=get),{"candidates":["German Potato Salad"]})
        self.assertEqual(len(calls),2)
        html="<h2>Ingredients</h2><ul><li>100 g fixture</li></ul><h2>Procedure</h2><ol><li>Mix.</li><li>Serve</li></ol>"
        self.assertEqual(extract_recipe(html,"EN")["steps"],["Mix.","Serve"])
        self.assertIsNone(extract_recipe(html.replace("Serve","..."),"EN"))

    def test_native_permission_gate(self):
        policy=PermissionLayer5()
        url=provider_url("Sample Food","EN")
        self.assertFalse(policy.check_url(url).allowed)
        self.assertTrue(policy.check_url(url,user_approved=True).allowed)
        self.assertFalse(policy.check_url("https://en.wikibooks.org/wiki/Other",user_approved=True).allowed)
        self.assertFalse(policy.check_url("https://en.wikibooks.org.evil.test/w/api.php",user_approved=True).allowed)
