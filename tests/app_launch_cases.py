"""Application launch consent; all executables and launches are simulated."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch, MagicMock

ROOT=Path(__file__).resolve().parents[1]
for folder in (ROOT/"COLNIK-6.x",ROOT/"COLNIK-6.x"/"EXECUTE"):
    if str(folder) not in sys.path:
        sys.path.insert(0,str(folder))
import executor
from colnik_manager import Colnik
import app_launch_policy as policy
from app_launch_approval import handle_application

class AppLaunchTests(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(TemporaryDirectory())).resolve()
        self.win=self.root/"windows"
        for rel in policy.CATALOG.values():
            path=self.win.joinpath(*rel)
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b"fixture executable, never executed")
        stack.enter_context(patch.object(policy,"windows_root",return_value=self.win))
        self.launch=stack.enter_context(patch("executor_actions.subprocess.Popen",return_value=object()))
        stack.enter_context(redirect_stdout(StringIO()))
        for logger in ("info","warning","error","executed"):
            stack.enter_context(patch.object(executor,logger))
        self.col=Colnik(str(self.root/"responses.json"))
        self.clock=1000.
        self.wall=1700000000.
        stack.enter_context(patch("colnik_manager.time.monotonic",side_effect=lambda:self.clock))
        stack.enter_context(patch("colnik_manager.time.time",side_effect=lambda:self.wall))

    def proposal(self, app_id="notepad", request_id="fixture-request"):
        params=policy.resolve_app(app_id)
        return {"request_id":request_id,"origin":"USER","action":"OPEN_APP",
                "target":params["target"], "payload":{key:value for key,value in params.items() if key!="target"},
                "_epoch_created":self.wall,"ttl":120,"requires_confirmation":True}

    def offer(self,row):
        result=self.col.begin_confirmation(row,route="app")
        self.assertEqual("WAITING_CONFIRMATION",result["status"],result)
        return result["approval_id"]

    def grant(self,row):
        approval_id=self.offer(row)
        result=self.col.finish_confirmation(row,approval_id,True)
        self.assertEqual("APPROVED",result["status"],result)
        return result

    def test_exact_catalogue_and_ordinary_knowledge(self):
        for app_id, aliases in policy.ALIASES.items():
            for alias in aliases:
                for verb in ("otvor","OTVOR","spusti","open","launch","start","run"):
                    with self.subTest(alias=alias,verb=verb):
                        self.assertEqual(app_id,policy.parse_application_request(f"{verb} {alias}"))
        for q,app_id in (("Otvor kalkulačku","calculator"),("Spusti poznámkový blok","notepad"),
                         ("Otvor správcu úloh","task_manager"),("Otvor Prieskumníka","explorer")):
            self.assertEqual(app_id,policy.parse_application_request(q))
        for q in ("What is a calculator?","Čo je kalkulačka?","Show source","Zobraziť zdroj",
                  "Can you open Notepad?","Môžeš otvoriť kalkulačku?","Ahoj SIRIUS, otvor notepad"):
            self.assertIsNone(policy.parse_application_request(q))
        for target in ("unknown","notepad.exe --fixture","notepad & placeholder",
                       "notepad; placeholder","https://example.invalid","C:/fixture/notepad.exe",
                       "cmd","powershell","calc.exe foo","notepadd","notepad.exe.exe",""):
            for verb in ("open","otvor","launch","spusti"):
                self.assertEqual("",policy.parse_application_request(verb+" "+target))
        self.assertIsNone(policy.parse_application_request("run fixture",terminal=True))
        self.launch.assert_not_called()

    def test_every_catalogue_entry_requires_native_yes_and_fresh_receipt(self):
        for i, app_id in enumerate(policy.CATALOG):
            row=self.proposal(app_id,f"fixture-{i}")
            offered=self.offer(row)
            self.launch.assert_not_called() if i==0 else self.assertEqual(i,self.launch.call_count)
            decision=self.col.finish_confirmation(row,offered,True)
            result=self.col.executor.execute(decision)
            self.assertEqual("OK",result["status"],result)
            self.launch.assert_called_with([row["target"]],cwd=row["payload"]["cwd"],shell=False)
            self.assertEqual("DENIED",self.col.executor.execute(decision)["status"])
            self.assertEqual(i+1,self.launch.call_count)

    def test_scope_and_module_cannot_be_forged(self):
        row=self.proposal()
        for change in (
                {"origin":"AUTONOMY"},{"origin":"PROFESSOR"},{"origin":"ENVOY"},
                {"target":str(self.root/"other.exe")},{"requires_confirmation":False},
                {"ttl":121},{"ttl":True},{"ttl":0},{"ttl":float("inf")},
                {"_epoch_created":self.wall-121}):
            self.assertEqual("DENIED",self.col.begin_confirmation(dict(row,**change),route="app")["status"])
        for field,value in (("args",["fixture"]),("cwd",str(self.root)),("sha256","0"*64),
                            ("app_id","unknown"),("risk","unknown"),("extra",True),
                            ("target",row["target"])):
            bad=deepcopy(row);bad["payload"][field]=value
            self.assertEqual("DENIED",self.col.begin_confirmation(bad,route="app")["status"])
        self.assertEqual("DENIED",self.col.begin_confirmation(row,route="regular")["status"])
        fake={"status":"APPROVED","request_id":row["request_id"],"action":"OPEN_APP",
              "params":dict(row["payload"],target=row["target"]),"approval_id":"fake","approval_route":"app"}
        self.assertEqual("DENIED",self.col.executor.execute(fake)["status"])
        self.launch.assert_not_called()

    def test_denial_expiry_changed_file_and_changed_proposal(self):
        row=self.proposal()
        for denied in (False,None,"YES",1):
            key=self.offer(row)
            self.assertEqual("DENIED",self.col.finish_confirmation(row,key,denied)["status"])
            self.assertEqual("DENIED",self.col.finish_confirmation(row,key,True)["status"])
        key=self.offer(row); self.clock+=121
        self.assertEqual("DENIED",self.col.finish_confirmation(row,key,True)["status"])
        key=self.offer(row)
        modified=deepcopy(row);modified["payload"]["args"]=["fixture"]
        self.assertEqual("DENIED",self.col.finish_confirmation(modified,key,True)["status"])
        self.assertEqual("DENIED",self.col.finish_confirmation(row,key,True)["status"])
        key=self.offer(row)
        Path(row["target"]).write_bytes(b"changed")
        self.assertEqual("DENIED",self.col.finish_confirmation(row,key,True)["status"])
        current=self.proposal()
        decision=self.grant(current)
        Path(current["target"]).write_bytes(b"changed after approval")
        self.assertEqual("ERROR",self.col.executor.execute(decision)["status"])
        self.assertEqual("DENIED",self.col.executor.execute(decision)["status"])
        self.launch.assert_not_called()

    def test_parallel_replay_restart_and_failure_consumes_approval(self):
        row=self.proposal()
        decision=self.grant(row)
        with ThreadPoolExecutor(max_workers=12) as pool:
            outcomes=list(pool.map(lambda _:self.col.executor.execute(decision),range(80)))
        self.assertEqual(1,sum(r["status"]=="OK" for r in outcomes))
        self.assertEqual(1,self.launch.call_count)
        second=Colnik(str(self.root/"responses.json"))
        self.assertEqual("DENIED",second.executor.execute(decision)["status"])
        pending=second.begin_confirmation(row,route="app")
        fresh=second.finish_confirmation(row,pending["approval_id"],True)
        self.assertEqual("DENIED",second.executor.execute(fresh)["status"])
        self.assertEqual(1,self.launch.call_count)
        changed=self.proposal(request_id="failure")
        decision=self.grant(changed)
        self.launch.side_effect=OSError("simulated failure")
        self.assertEqual("ERROR",self.col.executor.execute(decision)["status"])
        self.assertEqual("DENIED",self.col.executor.execute(decision)["status"])
        self.assertEqual(2,self.launch.call_count)

    def test_native_dialog_no_auto_actions_and_fresh_ids(self):
        ids=[]
        with patch.object(self.col,"begin_confirmation",wraps=self.col.begin_confirmation) as begin:
            for language in ("SK","EN"):
                for app_id in policy.CATALOG:
                    for confirm in (False,True):
                        window=SimpleNamespace(create_confirmation_dialog=MagicMock(return_value=confirm))
                        result=handle_application(self.col,window,app_id,language)
                        self.assertEqual("OK" if confirm else "CANCELLED",result["status"],result)
                        window.create_confirmation_dialog.assert_called_once()
                        self.assertIn(policy.resolve_app(app_id)["target"],window.create_confirmation_dialog.call_args.args[1])
                        ids.append(begin.call_args.args[0]["request_id"])
            self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(10,self.launch.call_count)
        self.assertEqual("DENIED",handle_application(self.col,None,"notepad","SK")["status"])
        self.assertEqual("DENIED",handle_application(self.col,None,"","EN")["status"])
        self.assertEqual(10,self.launch.call_count)

    def test_legacy_direct_route_does_not_execute_even_if_forged(self):
        from runtime5.workflow_engine_5 import WorkflowEngine5
        from runtime5.input_parser_5 import InputParser5
        with patch("runtime5.workflow_step_registry_5.WorkflowStepRegistry5.init_defaults"):
            workflow=WorkflowEngine5(SimpleNamespace(language="EN"))
        for text in ("Otvor notepad","Open calculator","Zobraziť neznámy cieľ","Open unknown"):
            parsed=InputParser5().parse(text)
            self.assertEqual("OPEN_APP",parsed.get("intent"),parsed)
            self.assertEqual("DENIED",workflow.execute(parsed)["status"])
        self.assertEqual("DENIED",workflow.execute({"route":"OPEN_APP","entity":"notepad","status":"APPROVED"})["status"])
        self.launch.assert_not_called()
