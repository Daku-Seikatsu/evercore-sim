"""Fixed-contract authoring, no-fallback repair, and independent simulation evidence."""
import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from evercore.genesis_architect import (architect, extract_contract, validate_contract,
                                         verify_contract, MAX_SEED, contract_schema, _expand_extracted_contract, _initial_count_hints)
from evercore.genesis_cli import main
from evercore.genesis_planner import attr, entity, group, rule, effect
from evercore.genesis_studio import GenesisStudio


def check(id, kind, actor="", target="", op="", side="", attribute="", result_type="", value=0):
    return dict(id=id,description=id.replace("_"," "),kind=kind,actor=actor,target=target,
                op=op,side=side,attribute=attribute,result_type=result_type,value=value)


def workshop():
    return {"schema":1,"name":"Ink courier","width":8,"height":8,"capacity":8,
            "types":[entity("depot","Depot",attr("ink",10)),entity("courier","Courier",attr("ink",0))],
            "groups":[group("depot",1,1,1),group("courier",1,1,1)],
            "rules":[rule("deliver","Collect ink","courier",
                          [effect("transfer","ink",2,side="target")],target="depot")]}


def contract():
    return {"checks":[check("courier_count","initial_count","courier",value=1),
                      check("depot_count","initial_count","depot",value=1),
                      check("transfer","active_effect","courier","depot","transfer","target","ink",value=2),
                      check("stock","stock_total",attribute="ink",value=10),
                      check("deliver","final_type_stock","courier",attribute="ink",value=10)],
            "unsupported":["Weather visuals are not a mechanics assertion"]}


def extracted():
    return {"checks":[
        {"id":"courier_count","description":"courier count","kind":"initial_count","actor":"courier","value":1},
        {"id":"depot_count","description":"depot count","kind":"initial_count","actor":"depot","value":1},
        {"id":"transfer","description":"transfer","kind":"active_effect","actor":"courier","target":"depot","op":"transfer","side":"target","attribute":"ink","value":2},
        {"id":"stock","description":"stock","kind":"stock_total","attribute":"ink","value":10},
        {"id":"deliver","description":"deliver","kind":"final_type_stock","actor":"courier","attribute":"ink","value":10}],
        "unsupported":["Weather visuals are not a mechanics assertion"]}


class ArchitectTests(unittest.TestCase):
    def test_exact_contract_evidence_and_immutability(self):
        pack=workshop();c=contract();before=copy.deepcopy((pack,c))
        report=verify_contract(pack,c)
        self.assertEqual((pack,c),before)
        self.assertEqual(report,verify_contract(pack,c))
        self.assertTrue(report["passed"])
        self.assertTrue(report["exact_replay"])
        self.assertEqual(report["seed_count"],3)
        self.assertEqual(report["days"],5)
        self.assertEqual([x["actual"] for x in report["checks"][3]["evidence"]],[[10,10]]*3)
        self.assertEqual([x["actual"] for x in report["checks"][4]["evidence"]],[10]*3)
        self.assertEqual(report["checks"][2]["matching_rules"],["deliver"])

    def test_missing_type_and_multi_effect_rule_not_mistaken_for_execution(self):
        c={"checks":[check("absent","final_count","missing",value=0)],"unsupported":[]}
        self.assertFalse(verify_contract(workshop(),c)["passed"])
        p=workshop();p["rules"][0]["effects"].append(effect("emit"))
        report=verify_contract(p,contract())
        self.assertTrue(report["state_changes_all_seeds"])
        self.assertFalse(report["checks"][2]["passed"])
        self.assertFalse(report["passed"])

    def test_effect_must_act_in_all_seeds(self):
        p=workshop();p["rules"][0]["chance"]=0
        report=verify_contract(p,contract())
        self.assertFalse(report["state_changes_all_seeds"])
        self.assertFalse(report["passed"])
        self.assertEqual([x["actual"] for x in report["checks"][2]["evidence"]],[0,0,0])

    def test_extract_and_repair_fixed_contract(self):
        c=contract();bad=workshop();bad["rules"][0]["effects"][0]["value"]=1
        with patch("evercore.genesis_architect.OllamaPlanner._chat",side_effect=[extracted(),bad,workshop()]) as chat:
            proposed=extract_contract("One courier collects ink from a depot.")
            accepted=architect("One courier collects ink from a depot.",proposed)
            self.assertEqual(chat.call_count,3)
            self.assertTrue(accepted["accepted"])
            self.assertEqual(accepted["contract"],c)
            first,second=accepted["attempts"]
            self.assertFalse(first["passed"]);self.assertTrue(second["passed"])
            for call in chat.call_args_list[1:]:
                payload=json.loads(call.args[0])
                self.assertFalse(payload["stream"]);self.assertFalse(payload["think"])
                self.assertEqual(json.loads(payload["messages"][1]["content"])["reviewed_contract"],c)
            correction=json.loads(json.loads(chat.call_args_list[2].args[0])["messages"][1]["content"])
            self.assertIn("repair_feedback",correction)
            self.assertEqual({x["id"] for x in correction["repair_feedback"]["failed_checks"]},{"transfer","deliver"})
            self.assertEqual(accepted["backend"],"ollama")

    def test_compact_variants_preserve_assertions_and_reject_extra_fields(self):
        schema=contract_schema()
        variants=schema["properties"]["checks"]["items"]["anyOf"]
        self.assertTrue(all(v["additionalProperties"] is False for v in variants))
        self.assertEqual(_expand_extracted_contract(extracted()),contract())
        for update in ({"target":"depot"},{"op":"transfer"},{"attribute":"ink"},{"value":True},{"actor":"../escape"}):
            malformed=extracted();malformed["checks"][0].update(update)
            with self.assertRaises(ValueError):_expand_extracted_contract(malformed)
        # Inapplicable fields must not be silently dropped, even if empty.
        malformed=extracted();malformed["checks"][0]["target"]=""
        with self.assertRaises(ValueError):_expand_extracted_contract(malformed)
        for record in (
            {"id":"convert","description":"conversion","kind":"active_effect","actor":"seed","target":"","side":"actor","op":"convert","result_type":"flower"},
            {"id":"move","description":"movement","kind":"active_effect","actor":"seed","target":"","side":"actor","op":"wander"},
            {"id":"add","description":"increment","kind":"active_effect","actor":"seed","target":"","side":"actor","op":"add","attribute":"growth","value":1},
        ):
            check=_expand_extracted_contract({"checks":[record],"unsupported":[]})["checks"][0]
            self.assertEqual({key:check[key] for key in record},record)

    def test_extraction_retries_invalid_model_shape_without_fallback(self):
        malformed=extracted();malformed["checks"][0]["op"]="UNTRUSTED_RAW"
        with patch("evercore.genesis_architect.OllamaPlanner._chat",side_effect=[malformed,extracted()]) as chat:
            result=extract_contract("One courier collects ink")
        self.assertEqual(result,contract())
        self.assertEqual(chat.call_count,2)
        correction=json.loads(json.loads(chat.call_args_list[-1].args[0])["messages"][1]["content"])
        self.assertIn("correction",correction)
        self.assertNotIn("UNTRUSTED_RAW",str(correction))
        with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=malformed) as chat:
            with self.assertRaisesRegex(ValueError,"after two attempts"):extract_contract("One courier collects ink")
        self.assertEqual(chat.call_count,2)

    def test_initial_count_hints_distinguish_headcounts_and_stock(self):
        prompt=("Use exactly one depot and exactly one courier, both with integer ink. "
                "Depot starts with 10 ink, courier 0. Each day collect exactly 2 ink.")
        self.assertEqual(_initial_count_hints(prompt),{"depot":1,"courier":1})
        self.assertEqual(_initial_count_hints("Every day collect exactly 2 ink."),{})
        wrong=extracted();wrong["checks"][0]["value"]=0;wrong["checks"][1]["value"]=10
        with patch("evercore.genesis_architect.OllamaPlanner._chat",side_effect=[wrong,extracted()]) as chat:
            result=extract_contract(prompt)
        self.assertEqual(result,contract());self.assertEqual(chat.call_count,2)
        payload=json.loads(json.loads(chat.call_args_list[-1].args[0])["messages"][1]["content"])
        self.assertEqual(payload["initial_entity_count_hints"],{"depot":1,"courier":1})
        self.assertIn("headcount",payload["correction"])
        with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=wrong):
            with self.assertRaisesRegex(ValueError,"headcount"):extract_contract(prompt)

    def test_initial_type_stock_distinct_from_count(self):
        c=contract()
        c["checks"].extend([check("depot_ink","initial_type_stock","depot",attribute="ink",value=10),
                           check("courier_ink","initial_type_stock","courier",attribute="ink",value=0)])
        result=verify_contract(workshop(),c)
        self.assertTrue(result["passed"])
        self.assertEqual([x["actual"] for x in result["checks"][-2]["evidence"]],[10]*3)
        c["checks"][-2]["value"]=1
        self.assertFalse(verify_contract(workshop(),c)["passed"])

    def test_exhausted_repair_never_accepts_or_falls_back(self):
        p=workshop();p["rules"][0]["chance"]=0
        with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=p) as chat:
            result=architect("Ink courier",contract())
        self.assertEqual(chat.call_count,2)
        self.assertFalse(result["accepted"])
        self.assertNotIn("pack",result)
        self.assertEqual(result["contract"],contract())
        self.assertTrue(all(not a["passed"] for a in result["attempts"]))

    def test_invalid_draft_repair_without_echoing_model_text(self):
        broken=workshop();broken["secret"]="UNTRUSTED_CONTENT"
        with patch("evercore.genesis_architect.OllamaPlanner._chat",side_effect=[broken,workshop()]) as chat:
            result=architect("Ink courier",contract())
        self.assertTrue(result["accepted"])
        self.assertNotIn("UNTRUSTED_CONTENT",str(result["attempts"]))
        self.assertNotIn("UNTRUSTED_CONTENT",str(chat.call_args_list[-1]))

    def test_strict_contract_before_local_model_call(self):
        c=contract()
        for update in ({"kind":"execute"},{"value":True},{"actor":"../private"},
                       {"target":"depot"},{"description":"bad\nlabel"},{"extra":1}):
            invalid=copy.deepcopy(c);invalid["checks"][0].update(update)
            with patch("evercore.genesis_architect.OllamaPlanner._chat") as chat:
                with self.assertRaises(ValueError):architect("Test",invalid)
                chat.assert_not_called()
        with self.assertRaises(ValueError):validate_contract({"checks":[c["checks"][0]]*2,"unsupported":[]})
        with self.assertRaises(ValueError):validate_contract({"checks":c["checks"]*2,"unsupported":[]})
        with patch("evercore.genesis_architect.OllamaPlanner._chat") as chat:
            with self.assertRaises(ValueError):architect("Test",c,seed=MAX_SEED)
            chat.assert_not_called()

    def test_cli_failed_draft_does_not_write(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"contract.json";path.write_text(json.dumps(contract()),encoding="utf-8")
            target=Path(d)/"out.json"
            bad=workshop();bad["rules"][0]["chance"]=0
            with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=bad),redirect_stdout(io.StringIO()) as out:
                code=main(["architect","--prompt","Ink courier","--contract",str(path),"--out",str(target)])
            self.assertEqual(code,1);self.assertFalse(target.exists())
            self.assertFalse(json.loads(out.getvalue())["accepted"])
            with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=workshop()),redirect_stdout(io.StringIO()):
                self.assertEqual(main(["architect","--prompt","Ink courier","--contract",str(path),"--out",str(target)]),0)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["verify-contract",str(target),str(path)]),0)

    def test_studio_architect_job_read_only_and_strict(self):
        with tempfile.TemporaryDirectory() as d:
            studio=GenesisStudio(Path(d)/"world.db")
            request={"op":"architect","prompt":"Ink courier","model":"qwen3:4b","seed":42,"contract":contract()}
            with self.assertRaises(ValueError):studio.dispatch({**request,"contract":{}})
            self.assertIsNone(studio.job)
            with patch("evercore.genesis_architect.OllamaPlanner._chat",return_value=workshop()):
                self.assertEqual(studio.dispatch(request)["job"]["status"],"pending")
                deadline=time.monotonic()+5
                while studio.dispatch({"op":"state"})["job"]["status"]=="pending" and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertEqual(studio.job["status"],"ready")
                self.assertTrue(studio.job["result"]["accepted"])
            self.assertFalse(studio.store.path.exists())
            self.assertIsNone(studio.world)
