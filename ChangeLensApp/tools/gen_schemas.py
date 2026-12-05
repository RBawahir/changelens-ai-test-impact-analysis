"""Generate the JSON Schemas in changelens/schemas/ (the data contracts between
agents). Run: python tools/gen_schemas.py"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "changelens" / "schemas"

S = {"type": "string"}
SN = {"type": ["string", "null"]}
B = {"type": "boolean"}
N = {"type": "number"}
I = {"type": "integer"}
SA = {"type": "array", "items": S}
CONF = {"enum": ["High", "Medium", "Low"]}
REQ = {"type": "string", "pattern": r"^(FR|NFR)-\d+$"}
TC = {"type": "string", "pattern": r"^TC-\d+$"}
CHG = {"type": "string", "pattern": r"^CHG-\d+$"}
REQS = {"type": "array", "items": REQ}
CHGS = {"type": "array", "items": CHG}
TCS = {"type": "array", "items": TC}


def obj(props, required=None, extra=False):
    return {"type": "object", "properties": props, "required": required if required is not None else list(props),
            "additionalProperties": extra}


def arr(item, min_items=0):
    d = {"type": "array", "items": item}
    if min_items:
        d["minItems"] = min_items
    return d


def doc(title, schema):
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": title, **schema}


schemas = {}

# 1. Baseline Ingestion -- LLM part (dependency inference)
schemas["baseline_ingestion.output"] = doc("BaselineInference", obj({
    "dependencies": arr(obj({
        "req_id": REQ, "reads": SA, "writes": SA, "states": SA, "endpoints": SA,
        "rationale": S, "inferred": B, "confidence": CONF,
    }), 1),
    "tc_dependencies": arr(obj({
        "tc_id": TC, "depends_on": SA, "note": S,
    })),
    "notes": SA,
}))

# Full Baseline Model (deterministic + inferred)
schemas["baseline_model"] = doc("BaselineModel", obj({
    "product": S, "version": S,
    "requirements": arr(obj({"id": REQ, "kind": S, "title": S, "text": S, "acceptance_criteria": SA,
                             "user_stories": SA})),
    "user_stories": arr({"type": "object"}),
    "endpoints": arr({"type": "object", "required": ["method", "path", "req_ids"]}),
    "schemas": arr({"type": "object", "required": ["name", "fields"]}),
    "test_cases": arr(obj({"id": TC, "req_ids": SA, "area": S, "type": S, "priority": S, "title": S,
                           "preconditions": S, "steps": S, "test_data": S, "expected": S, "test_ref": S})),
    "test_functions": arr({"type": "object", "required": ["ref", "file", "function", "tc_ids"]}),
    "links": obj({"req_to_tc": {"type": "object"}, "tc_to_function": {"type": "object"},
                  "endpoint_to_req": {"type": "object"}}),
    "dependencies": arr({"type": "object"}),
    "tc_dependencies": arr({"type": "object"}),
    "sections": {"type": "object"},
    "gaps": arr(obj({"type": S, "id": S, "detail": S})),
    "sources": {"type": "object"},
}, required=["product", "version", "requirements", "endpoints", "test_cases", "test_functions", "links",
             "dependencies", "gaps"], extra=True))

# 2. CR Analyzer
schemas["cr_analyzer.output"] = doc("ChangeItems", obj({
    "cr_id": S, "title": S, "summary": S,
    "items": arr(obj({
        "id": CHG, "type": {"enum": ["Modify", "Add", "Remove", "Rename", "NFR change"]},
        "title": S, "description": S, "source_excerpt": S, "acceptance_criteria": SA,
        "priority": {"enum": ["Must have", "Should have", "Could have"]},
    }), 1),
    "ambiguities": arr(obj({
        "id": {"type": "string", "pattern": r"^AMB-\d+$"}, "chg_ids": CHGS, "question": S,
        "why_it_matters": S, "default_assumption": S,
    })),
}))

# 3. Requirement Impact
CHANGE_TYPES = ["Modified", "Deprecated", "New", "Indirectly impacted", "Regression-only", "Not impacted"]
schemas["requirement_impact.output"] = doc("RequirementImpact", obj({
    "impacts": arr(obj({
        "impact_id": {"type": "string", "pattern": r"^IMP-R-\d+$"}, "req_id": REQ, "v10_text": S,
        "change_type": {"enum": CHANGE_TYPES}, "chg_ids": CHGS, "v11_text": SN, "rationale": S,
        "confidence": CONF, "inferred": B,
    }), 1),
    "proposed_requirements": arr(obj({
        "impact_id": {"type": "string", "pattern": r"^IMP-R-\d+$"}, "id": REQ, "title": S, "text": S,
        "acceptance_criteria": SA, "chg_ids": CHGS, "status": {"const": "proposed"},
    })),
}))

# 4. API Impact
schemas["api_impact.output"] = doc("ApiImpact", obj({
    "changes": arr(obj({
        "impact_id": {"type": "string", "pattern": r"^IMP-A-\d+$"}, "method": S, "path": S, "element": S,
        "kind": {"enum": ["request", "response", "status", "default", "enum", "behaviour", "schema"]},
        "before": S, "after": S, "breaking": B, "rationale": S, "chg_ids": CHGS, "req_ids": REQS,
        "confidence": CONF,
    })),
    "new_endpoints": arr(obj({
        "impact_id": {"type": "string", "pattern": r"^IMP-A-\d+$"}, "method": S, "path": S, "purpose": S,
        "req_ids": REQS, "chg_ids": CHGS, "status": {"const": "proposed"},
    })),
}))

# 5. Test Case Impact
ACTIONS = ["Keep", "Modify", "Re-baseline", "Retire"]
TECHNIQUES = ["Boundary value analysis", "Equivalence partitioning", "State transition", "Decision table",
              "Error guessing", "Negative testing", "Use case", "Performance measurement", "Data migration check"]
schemas["test_case_impact.output"] = doc("TestCaseImpact", obj({
    "actions": arr(obj({
        "impact_id": {"type": "string", "pattern": r"^IMP-T-\d+$"}, "tc_id": TC, "action": {"enum": ACTIONS},
        "reason": S, "chg_ids": CHGS, "req_ids": REQS,
        "predicted_v10_on_v11": {"enum": ["pass", "fail", "uncertain"]}, "prediction_reason": S,
        "field_changes": obj({"title": S, "preconditions": S, "steps": S, "test_data": S, "expected": S},
                             required=[]),
        "confidence": CONF,
    }), 1),
    "new_test_cases": arr(obj({
        "new_id": {"type": "string", "pattern": r"^NTC-\d+$"}, "impact_id": {"type": "string", "pattern": r"^IMP-T-\d+$"},
        "title": S, "req_ids": {"type": "array", "items": REQ, "minItems": 1},
        "chg_ids": {"type": "array", "items": CHG, "minItems": 1}, "technique": {"enum": TECHNIQUES},
        "area": {"enum": ["api", "ui"]}, "type": S, "priority": {"enum": ["high", "medium", "low"]},
        "preconditions": S, "steps": S, "test_data": S, "expected": S, "amb_ids": SA,
    })),
    "coverage_gaps": arr(obj({"req_id": REQ, "gap": S, "covered_by_new": SA})),
}))

# 6. Test Code Impact
schemas["test_code_impact.output"] = doc("TestCodeImpact", obj({
    "items": arr(obj({
        "file": S, "function": S, "tc_ids": SA,
        "action": {"enum": ["Assertion change", "Test data change", "New fixture", "New test", "Removal", "No change"]},
        "detail": S, "effort_hours": N,
    }), 1),
}))

# 7. Risk & Regression
LVL = {"enum": ["High", "Medium", "Low"]}
schemas["risk_regression.output"] = doc("RiskRegression", obj({
    "risks": arr(obj({"chg_id": CHG, "likelihood": LVL, "impact": LVL, "level": LVL, "rationale": S,
                      "mitigation": S}), 1),
    "regression": obj({"must_run": TCS, "should_run": TCS, "full_regression_recommended": B, "rationale": S}),
    "effort": obj({"design_hours": N, "code_hours": N, "execution_hours": N, "total_hours": N,
                   "assumptions": SA}),
}))

# 8. Report Writer (LLM part)
schemas["report_writer.output"] = doc("ReportNarrative", obj({
    "executive_summary": S,
    "key_messages": SA,
    "indirect_impacts": arr(obj({
        "id": {"type": "string", "pattern": r"^HID-\d+$"}, "title": S, "description": S, "how_found": S,
        "chg_ids": CHGS, "req_ids": REQS, "tc_ids": SA,
    })),
    "recommendation": S,
}))

# 9. TCD Updater (LLM part)
schemas["tcd_updater.output"] = doc("TcdUpdateDraft", obj({
    "modified": arr(obj({
        "tc_id": TC, "fields": obj({"title": S, "preconditions": S, "steps": S, "test_data": S, "expected": S},
                                   required=[]),
        "revision_note": S,
    })),
    "new": arr(obj({
        "new_id": {"type": "string", "pattern": r"^NTC-\d+$"}, "title": S, "req_ids": REQS, "area": S, "type": S,
        "priority": S, "preconditions": S, "steps": S, "test_data": S, "expected": S, "planned_test_ref": S,
    })),
    "retired": arr(obj({"tc_id": TC, "reason": S})),
}))

OUT.mkdir(parents=True, exist_ok=True)
for name, sch in schemas.items():
    (OUT / f"{name}.json").write_text(json.dumps(sch, indent=2), encoding="utf-8")
print(f"wrote {len(schemas)} schemas to {OUT}")
