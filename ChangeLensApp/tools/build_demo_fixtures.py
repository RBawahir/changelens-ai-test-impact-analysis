"""Write the Demo Mode fixtures to demo/fixtures/books_tracker_cr001/ and check
them against the JSON schemas. Run: python tools/build_demo_fixtures.py"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from changelens.providers.base import validation_errors  # noqa: E402
import demo_fixtures_part1 as p1  # noqa: E402
import demo_fixtures_part2 as p2  # noqa: E402

OUT = ROOT / "demo" / "fixtures" / "books_tracker_cr001"
SCHEMAS = ROOT / "changelens" / "schemas"


def schema(name):
    return json.loads((SCHEMAS / f"{name}.json").read_text(encoding="utf-8"))


def tcd_draft(tci):
    modified = []
    for a in tci["actions"]:
        if a["action"] in ("Modify", "Re-baseline"):
            modified.append({"tc_id": a["tc_id"], "fields": a["field_changes"],
                             "revision_note": f"{a['action']} for {', '.join(a['chg_ids'])}: {a['reason']}"})
    plan = {}
    for it in p2.TEST_CODE["items"]:
        if it["action"] == "New test":
            fns = [f.strip() for f in it["function"].split("/")]
            for i, t in enumerate(it["tc_ids"]):
                plan[t] = f"tests/{it['file']}::{fns[min(i, len(fns) - 1)]}"
    new = []
    for n in tci["new_test_cases"]:
        new.append({"new_id": n["new_id"], "title": n["title"], "req_ids": n["req_ids"], "area": n["area"], "type": n["type"],
                    "priority": n["priority"], "preconditions": n["preconditions"], "steps": n["steps"],
                    "test_data": n["test_data"], "expected": n["expected"],
                    "planned_test_ref": plan.get(n["new_id"], "(to be automated)")})
    retired = [{"tc_id": a["tc_id"], "reason": a["reason"]} for a in tci["actions"] if a["action"] == "Retire"]
    return {"modified": modified, "new": new, "retired": retired}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tci1, tci2 = p2.tc_impact(1), p2.tc_impact(2)
    fixtures = {
        "baseline_ingestion": (p1.BASELINE, "baseline_ingestion.output"),
        "cr_analyzer": (p1.CR, "cr_analyzer.output"),
        "requirement_impact": (p1.REQ_IMPACT, "requirement_impact.output"),
        "api_impact": (p1.API_IMPACT, "api_impact.output"),
        "test_case_impact.attempt-1": (tci1, "test_case_impact.output"),
        "test_case_impact.attempt-2": (tci2, "test_case_impact.output"),
        "test_code_impact": (p2.TEST_CODE, "test_code_impact.output"),
        "risk_regression": (p2.RISK, "risk_regression.output"),
        "report_writer": (p2.REPORT, "report_writer.output"),
        "tcd_updater": (tcd_draft(tci2), "tcd_updater.output"),
    }
    ok = True
    for name, (data, sch) in fixtures.items():
        errs = validation_errors(data, schema(sch))
        if errs:
            ok = False
            print(f"SCHEMA FAIL {name}: {errs[:5]}")
        (OUT / f"{name}.json").write_text(json.dumps({"task": name.split(".")[0], "curated": True, "response": data},
                                                     indent=1, ensure_ascii=False), encoding="utf-8")

    # Numbers quoted in the narrative must match the data.
    ri = p1.REQ_IMPACT["impacts"]
    changed = sum(1 for i in ri if i["change_type"] in ("Modified", "Indirectly impacted"))
    breaking = sum(1 for c in p1.API_IMPACT["changes"] if c["breaking"])
    acts = Counter(a["action"] for a in tci2["actions"])
    preds = Counter(a["predicted_v10_on_v11"] for a in tci2["actions"])
    facts = {"changed reqs": changed, "breaking": breaking, "keep": acts["Keep"], "modify": acts["Modify"],
             "rebaseline": acts["Re-baseline"], "retire": acts["Retire"], "new": len(tci2["new_test_cases"]),
             "pass": preds["pass"], "fail": preds["fail"], "uncertain": preds["uncertain"],
             "chg": len(p1.CR["items"]), "amb": len(p1.CR["ambiguities"])}
    print("facts:", facts)
    text = p2.REPORT["executive_summary"] + " " + " ".join(p2.REPORT["key_messages"])
    expect = [(rf"{facts['changed reqs']} requirements change", "changed reqs"), (rf"{facts['changed reqs']} of 24 requirements", "changed reqs"),
              (rf"{facts['breaking']} API changes are breaking", "breaking"), (rf"{facts['breaking']} breaking API changes", "breaking"),
              (rf"{facts['keep']} keep", "keep"), (rf"{facts['modify']} modify", "modify"), (rf"{facts['rebaseline']} re-baseline", "rebaseline"),
              (rf"{facts['new']} new test cases", "new"), (rf"{facts['pass']} pass, {facts['fail']} fail, {facts['uncertain']} uncertain", "pass"),
              (rf"{facts['chg']} change items", "chg")]
    for pat, label in expect:
        if not re.search(pat, text):
            ok = False
            print(f"NARRATIVE MISMATCH ({label}): expected text matching /{pat}/")
    print("OK" if ok else "FIXTURE PROBLEMS FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
