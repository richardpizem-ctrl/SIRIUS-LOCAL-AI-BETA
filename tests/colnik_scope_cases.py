"""Test COLNIK native approval scope and expiry without touching user data."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest import TestCase
from unittest.mock import patch, MagicMock
import hashlib
import json
import os
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
for folder in (ROOT/"COLNIK-6.x",ROOT/"COLNIK-6.x"/"EXECUTE"):
    if str(folder) not in sys.path:
        sys.path.insert(0,str(folder))
import executor
from colnik_manager import Colnik
from approval_policy import MODULE_ACTIONS
from move_approval import resolve_move
from trash_approval import handle_trash_file


class ColnikScopeTests(TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(TemporaryDirectory())).resolve()
        stack.enter_context(redirect_stdout(StringIO()))
        self.run=stack.enter_context(patch.object(executor,"execute_action",return_value="fixture"))
        for logger in ("info","warning","error","executed"):
            stack.enter_context(patch.object(executor,logger))
        self.col=Colnik(str(self.root/"responses.json"))
        self.clock=1000.
        self.wall=1700000000.
        stack.enter_context(patch("colnik_manager.time.monotonic",side_effect=lambda:self.clock))
        stack.enter_context(patch("colnik_manager.time.time",side_effect=lambda:self.wall))

    def proposal(self,id="request-1",origin="USER",action="READ",payload=None,**extra):
        return dict(request_id=id,origin=origin,action=action,target=str(self.root/"fixture"),
                    payload={} if payload is None else payload,**extra)

    def offer(self,row,route="regular"):
        pending=self.col.begin_confirmation(row,route=route)
        self.assertEqual("WAITING_CONFIRMATION",pending["status"],pending)
        return pending["approval_id"]

    def grant(self,row,route="regular"):
        key=self.offer(row,route)
        approved=self.col.finish_confirmation(row,key,True)
        self.assertEqual("APPROVED",approved["status"],approved)
        return approved

    def denied(self,result):
        self.assertEqual("DENIED",result["status"],result)

    def test_module_policy_matrix(self):
        # OS-operation preflight must not inherit another module's permission.
        actions=("READ","WRITE","MOVE","DELETE","EXECUTE","SYSTEM_CHANGE","NAVIGATE","OPEN",
                 "CLASSIFY","REPORT_DUPLICATE","ARCHIVE_DUPLICATE")
        for origin in ("USER","AUTONOMY","PROFESSOR","ENVOY","UNKNOWN",None,["USER"]):
            for action in actions:
                row=self.proposal(origin=origin,action=action,
                                  payload={"source_file":str(self.root/"fixture"),"destination":str(self.root)})
                with self.subTest(origin=origin,action=action):
                    result=self.col.process(row)
                    expected=(isinstance(origin,str) and action in MODULE_ACTIONS.get(origin,()))
                    # OPEN is legacy and decision_engine rejects it independently.
                    self.assertEqual("WAITING_CONFIRMATION" if expected and action!="OPEN" else "DENIED",result["status"],result)
        self.run.assert_not_called()

    def test_invalid_or_expired_declared_ttl(self):
        for ttl in (None,False,True,0,-1,"3",float("inf"),float("nan"),86401):
            for outer in (False,True):
                row=self.proposal(payload={} if outer else {"ttl":ttl},_epoch_created=self.wall)
                if outer:row["ttl"]=ttl
                with self.subTest(ttl=ttl,outer=outer):
                    self.denied(self.col.process(row))
        for row in (self.proposal(payload={"ttl":10}),
                    self.proposal(ttl=10,timestamp="invalid"),
                    self.proposal(ttl=10,_epoch_created=self.wall+10),
                    self.proposal(ttl=2,_epoch_created=self.wall-2),
                    self.proposal(ttl=5,payload={"ttl":6},_epoch_created=self.wall),
                    self.proposal(ttl=5,_epoch_created="wrong")):
            self.denied(self.col.process(row))
        self.run.assert_not_called()

    def test_actual_autonomy_producer_uses_utc_and_epoch(self):
        from AUTONOMY.autonomy import proposal_to_request
        source=self.root/"autonomy.txt"
        source.write_text("test-only",encoding="utf-8")
        destination=self.root/"archive"
        destination.mkdir()
        row=proposal_to_request({"proposal_id":"fresh-autonomy","action":"MOVE","target":str(source),
                                 "payload":{"files":[str(source)],"destination":str(destination)}})
        self.assertEqual(self.wall,row["_epoch_created"])
        self.assertEqual(time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(self.wall)),row["timestamp"])
        self.assertEqual(300,row["ttl"])
        self.assertEqual("WAITING_CONFIRMATION",self.col.process(row)["status"])
        self.wall+=301
        self.denied(self.col.process(row))

    def test_valid_autonomy_top_level_timestamp_and_expiry(self):
        stamp=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(self.wall))
        row=self.proposal(origin="AUTONOMY",action="MOVE",ttl=300,timestamp=stamp,
                          payload={"source_file":str(self.root/"fixture"),"destination":str(self.root)})
        key=self.offer(row)
        self.clock+=121
        self.denied(self.col.finish_confirmation(row,key,True))
        self.wall+=301
        self.denied(self.col.process(row))

    def test_shorter_declared_ttl_bounds_dialog_and_issued_ticket(self):
        row=self.proposal(ttl=3,_epoch_created=self.wall)
        key=self.offer(row)
        self.clock+=4
        self.denied(self.col.finish_confirmation(row,key,True))
        row=self.proposal("new",ttl=3,_epoch_created=self.wall)
        approved=self.grant(row)
        self.clock+=4
        self.denied(self.col.executor.execute(approved))
        self.run.assert_not_called()

    def test_expired_before_yes_and_after_yes(self):
        row=self.proposal()
        for stage in ("before","after"):
            key=self.offer(row)
            if stage=="before":
                self.clock+=121
                self.denied(self.col.finish_confirmation(row,key,True))
            else:
                approved=self.col.finish_confirmation(row,key,True)
                self.clock+=120
                self.denied(self.col.executor.execute(approved))
        self.run.assert_not_called()

    def test_cancel_replay_and_new_attempt_cannot_inherit_old_yes(self):
        row=self.proposal()
        first=self.offer(row)
        second=self.offer(row)
        self.assertNotEqual(first,second)
        self.denied(self.col.finish_confirmation(row,first,True))
        self.denied(self.col.finish_confirmation(row,second,False))
        self.denied(self.col.finish_confirmation(row,second,True))
        third=self.offer(row)
        approved=self.col.finish_confirmation(row,third,True)
        self.denied(self.col.finish_confirmation(row,third,True))
        self.assertEqual("fixture",self.col.executor.execute(approved)["result"])
        self.denied(self.col.executor.execute(approved))
        self.run.assert_called_once()

    def test_request_scope_bound_before_native_yes(self):
        row=self.proposal(payload={"path":"a","risk":"normal","working_dir":"a"},priority="NORMAL")
        for fld,val in (("request_id","other"),("origin","AUTONOMY"),("action","MOVE"),
                        ("target","different target"),("priority","HIGH"),
                        ("payload",{"path":"b","risk":"high","working_dir":"b"})):
            with self.subTest(field=fld):
                key=self.offer(row)
                self.denied(self.col.finish_confirmation(dict(row,**{fld:val}),key,True))
                self.denied(self.col.finish_confirmation(row,key,True))
        self.run.assert_not_called()

    def test_issued_scope_cannot_be_modified(self):
        row=self.proposal(payload={"path":"a"})
        for fld,val in (("origin","AUTONOMY"),("action","NAVIGATE"),("params",{"path":"other"}),
                        ("request_id","other"),("approval_route","trash")):
            token=self.grant(row)
            with self.subTest(field=fld):
                self.denied(self.col.executor.execute(dict(token,**{fld:val})))
                self.denied(self.col.executor.execute(token))
        self.run.assert_not_called()

    def test_fake_or_raw_ipc_approved_blocks_without_current_issuer(self):
        row=dict(self.col.process(self.proposal()),status="APPROVED",approval_id="invented")
        self.denied(self.col.executor.execute(row))
        self.denied(executor.Executor(self.root/"executor_claims").execute(row))
        with patch.object(executor,"RESPONSES_PATH",str(self.root/"responses.json")), \
             patch.object(executor,"load_responses",return_value=[row]), \
             patch.object(executor,"save_feedback") as save:
            executor.process_responses()
            self.assertEqual([],save.call_args.args[0])
        self.run.assert_not_called()

    def test_restart_and_other_issuer_reject_old_grant(self):
        row=self.proposal()
        approved=self.grant(row)
        second=Colnik(str(self.root/"responses.json"))
        self.denied(second.executor.execute(approved))
        pending=self.offer(self.proposal("pending"))
        self.denied(second.finish_confirmation(self.proposal("pending"),pending,True))
        self.run.assert_not_called()

    def test_fresh_approval_id_for_each_attempt_100_distinct_requests(self):
        seen=set()
        for i in range(100):
            row=self.proposal(f"request-{i}")
            old=self.offer(row)
            current=self.offer(row)
            self.assertNotEqual(old,current)
            self.denied(self.col.finish_confirmation(row,old,True))
            approved=self.col.finish_confirmation(row,current,True)
            self.assertNotIn(current,seen)
            seen.add(current)
            self.assertEqual("fixture",self.col.executor.execute(approved)["result"])
            self.denied(self.col.executor.execute(approved))
        self.assertEqual(100,self.run.call_count)

    def test_new_grant_same_consumed_request_cannot_execute(self):
        row=self.proposal()
        first=self.grant(row)
        self.col.executor.execute(first)
        fresh=self.grant(row)
        self.assertNotEqual(first["approval_id"],fresh["approval_id"])
        self.denied(self.col.executor.execute(fresh))
        self.assertEqual("fixture",self.col.executor.execute(self.grant(self.proposal("new-attempt")))["result"])
        self.assertEqual(2,self.run.call_count)

    def test_concurrent_finish_and_execute_only_once(self):
        row=self.proposal()
        key=self.offer(row)
        barrier=Barrier(12)
        def finish(_):
            barrier.wait(timeout=10)
            return self.col.finish_confirmation(row,key,True)
        with ThreadPoolExecutor(max_workers=12) as pool:
            outcomes=list(pool.map(finish,range(12)))
        approved=[x for x in outcomes if x["status"]=="APPROVED"]
        self.assertEqual(1,len(approved))
        barrier=Barrier(12)
        def execute(_):
            barrier.wait(timeout=10)
            return self.col.executor.execute(approved[0])
        with ThreadPoolExecutor(max_workers=12) as pool:
            results=list(pool.map(execute,range(12)))
        self.assertEqual(11,sum(x.get("status")=="DENIED" for x in results))
        self.run.assert_called_once()

    def test_trash_grant_not_interchangeable_with_regular(self):
        row=self.proposal(action="MOVE",payload={"source_file":str(self.root/"fixture"),
                                                 "destination":str(self.root)})
        approved=self.grant(row,"trash")
        self.denied(self.col.executor.execute(approved))
        with self.assertRaises(ValueError):
            self.col.executor.execute_trash_file(approved,self.root)
        denied=self.col.begin_confirmation(dict(row,origin="AUTONOMY"),route="trash")
        self.denied(denied)
        self.run.assert_not_called()

    def make_move(self,id):
        source=self.root/(id+".txt")
        source.write_text("test-only",encoding="utf-8")
        dest=self.root/(id+"-destination")
        dest.mkdir()
        row=self.proposal(id,origin="AUTONOMY",action="MOVE",
            payload={"source_file":str(source),"destination":str(dest),"file_hash":hashlib.sha256(source.read_bytes()).hexdigest()})
        queue=self.root/(id+".json")
        queue.write_text(json.dumps({"proposals":[row]}),encoding="utf-8")
        return source,dest,row,queue

    def test_native_move_success_cancel_expiry_and_changed_scope_sk_en(self):
        from executor_actions import execute_action as real
        for lang in ("SK","EN"):
            for mode in ("success","cancel","expiry","change"):
                with self.subTest(lang=lang,mode=mode):
                    id=f"{lang}-{mode}"
                    source,dest,row,queue=self.make_move(id)
                    def dialog(title,message):
                        self.assertIn(str(source),message)
                        self.assertIn(str(dest/source.name),message)
                        if mode=="expiry": self.clock+=121
                        if mode=="change":
                            changed=deepcopy(row);changed["payload"]["destination"]=str(self.root)
                            queue.write_text(json.dumps({"proposals":[changed]}),encoding="utf-8")
                        return mode!="cancel"
                    window=SimpleNamespace(create_confirmation_dialog=dialog)
                    with patch.object(executor,"execute_action",wraps=real) as run:
                        result=resolve_move(self.col,window,queue,{"request_id":id,"decision":"APPROVE"},lang)
                        self.assertEqual(mode=="success",result["success"],result)
                        self.assertEqual(mode=="success",(dest/source.name).is_file())
                        self.assertEqual(mode!="success",source.exists())
                        self.assertEqual(int(mode=="success"),run.call_count)

    @unittest.skipUnless(os.name=="nt","Windows restore implementation")
    def test_native_trash_restore_success_and_cancel_sk_en(self):
        root=self.root/"trash"
        root.mkdir()
        for lang in ("SK","EN"):
            for accepted in (False,True):
                id=f"{lang}-{accepted}"
                source=root/(id+".txt")
                source.write_text("test-only",encoding="utf-8")
                dest=self.root/(id+".txt")
                manifest=self.root/(id+".json")
                manifest.write_text(json.dumps({id:{"trash_path":str(source),"original_path":str(dest)}}),encoding="utf-8")
                window=SimpleNamespace(create_confirmation_dialog=MagicMock(return_value=accepted))
                result=handle_trash_file(self.col,window,root,manifest,id,"KEEP",lang)
                self.assertEqual(accepted,result["success"],result)
                self.assertEqual(not accepted,source.exists())
                self.assertEqual(accepted,dest.exists())
                self.assertEqual(not accepted,id in json.loads(manifest.read_text(encoding="utf-8")))
