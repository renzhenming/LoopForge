import json
import pathlib
import sys

FAIL = "阻断：spec 关卡："
VALID_OQ_DISPOSITION = frozenset({"closed", "deferred", "spike", "human"})

def resolve_handoff_slice(h: dict, spec: dict) -> str:
    """Gate reads root slice; agents sometimes only set spec.slice."""
    root = str(h.get("slice") or "").strip()
    if root:
        return root
    return str(spec.get("slice") or "").strip()


def wave_ac_ids(w: dict) -> list[str]:
    ids = w.get("acIds")
    if isinstance(ids, list) and ids:
        return [str(x).strip() for x in ids if str(x).strip()]
    acs = w.get("acs")
    merged: list[str] = []
    if isinstance(acs, list):
        merged.extend(str(x).strip() for x in acs if str(x).strip())
    deferred = w.get("deferred")
    if isinstance(deferred, list):
        merged.extend(str(x).strip() for x in deferred if str(x).strip())
    return merged


def normalize_oq_disposition_item(item) -> dict | None:
    """Accept legacy string lines like 'verify_later: …' from spec agent output."""
    if isinstance(item, dict):
        d = str(item.get("disposition", "")).strip().lower()
        if d in VALID_OQ_DISPOSITION:
            return item
        return None
    if not isinstance(item, str):
        return None
    text = item.strip()
    if not text:
        return None
    head, _, tail = text.partition(":")
    key = head.strip().lower()
    note = (tail or text).strip()
    alias = {
        "verify_later": "deferred",
        "assume": "deferred",
        "assume_all_six": "deferred",
        "deferred": "deferred",
        "closed": "closed",
        "spike": "spike",
        "human": "human",
    }
    disp = alias.get(key)
    if disp is None:
        for k, v in alias.items():
            if key.startswith(k):
                disp = v
                break
    if disp is None:
        return None
    return {"disposition": disp, "note": note or text}


FORBIDDEN_ROOT_KEYS = frozenset(
    {
        "acs",
        "nonGoals",
        "touchpoints",
        "entrypoints",
        "callChain",
        "depsVerdict",
        "openQuestions",
        "parityItems",
        "risks",
        "dependencies",
        "dataSideEffects",
    }
)


def main() -> None:
    path = pathlib.Path("handoff.json")
    if not path.is_file():
        print(FAIL + "缺少 handoff.json")
        sys.exit(1)
    try:
        h = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(FAIL + "handoff.json 无法解析：" + str(exc))
        sys.exit(1)
    if h.get("schemaVersion") != 2:
        print(FAIL + "schemaVersion 必须为 2")
        sys.exit(1)
    bad_root = sorted(k for k in FORBIDDEN_ROOT_KEYS if k in h)
    if bad_root:
        print(
            FAIL
            + "根对象含非法字段 "
            + ", ".join(bad_root)
            + "；应写入 handoff.spec，且不得删除 handoff.discover"
        )
        sys.exit(1)
    c = str(h.get("complexity", "")).upper()
    if c not in ("S", "M", "L"):
        print(FAIL + "complexity 必须为 S、M 或 L")
        sys.exit(1)
    if c in ("M", "L"):
        discover = h.get("discover")
        if not isinstance(discover, dict):
            print(FAIL + "M/L 流程须保留 handoff.discover")
            sys.exit(1)
        eps = discover.get("entrypoints")
        if not isinstance(eps, list) or not eps:
            print(FAIL + "handoff.discover.entrypoints 必须为非空数组")
            sys.exit(1)
        chain = discover.get("callChain")
        if not isinstance(chain, list) or len(chain) < 1:
            print(FAIL + "handoff.discover.callChain 必须保留")
            sys.exit(1)
    spec = h.get("spec")
    if not isinstance(spec, dict):
        print(FAIL + "缺少 handoff.spec 对象")
        sys.exit(1)
    acs = spec.get("acs")
    if not isinstance(acs, list) or not acs:
        print(FAIL + "handoff.spec.acs 必须为非空数组")
        sys.exit(1)
    if not any(
        isinstance(a, dict) and str(a.get("priority", "core")).lower() == "core" for a in acs
    ):
        print(FAIL + "至少一条 priority=core 的 AC")
        sys.exit(1)
    if not pathlib.Path("spec.md").is_file():
        print(FAIL + "缺少 spec.md")
        sys.exit(1)
    if c in ("M", "L"):
        slice_id = resolve_handoff_slice(h, spec)
        if not slice_id:
            print(FAIL + "M/L 须设置 handoff 根级 slice（如 wave-1），勿只写在 spec 内")
            sys.exit(1)
        if not str(h.get("slice") or "").strip():
            h["slice"] = slice_id
            path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        plan = spec.get("deliveryPlan")
        if not isinstance(plan, dict):
            print(FAIL + "M/L 须填写 handoff.spec.deliveryPlan")
            sys.exit(1)
        waves = plan.get("waves")
        if not isinstance(waves, list) or not waves:
            print(FAIL + "deliveryPlan.waves 必须为非空数组")
            sys.exit(1)
        if len(waves) > MAX_DELIVERY_PLAN_WAVES:
            print(
                FAIL
                + f"deliveryPlan.waves 不得超过 {MAX_DELIVERY_PLAN_WAVES} 波（v2.4 B2 父流程交付槽），"
                + f"当前 {len(waves)} 波"
            )
            sys.exit(1)
        wave_ids = {str(w.get("id", "")).strip() for w in waves if isinstance(w, dict)}
        wave_ids.discard("")
        if str(slice_id).strip() not in wave_ids:
            print(FAIL + f"handoff.slice 不在 deliveryPlan.waves 中：{slice_id!r}")
            sys.exit(1)
        mutated_plan = False
        for w in waves:
            if not isinstance(w, dict):
                continue
            wid = str(w.get("id", "")).strip()
            ac_ids = wave_ac_ids(w) if isinstance(w, dict) else []
            if not ac_ids:
                print(
                    FAIL
                    + f"deliveryPlan 波次 {wid!r} 缺少非空 acIds（或 acs[] + deferred[]）"
                )
                sys.exit(1)
            if not isinstance(w.get("acIds"), list) or not w.get("acIds"):
                w["acIds"] = ac_ids
                mutated_plan = True
        if mutated_plan:
            path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for ac in acs:
        if not isinstance(ac, dict):
            continue
        ac_id = str(ac.get("id", "")).strip()
        refs = ac.get("evidenceRefs")
        if not ac_id:
            continue
        if not isinstance(refs, list) or not refs:
            print(FAIL + f"AC {ac_id!r} 缺少非空 evidenceRefs")
            sys.exit(1)
        if not any(str(r).strip() for r in refs):
            print(FAIL + f"AC {ac_id!r} evidenceRefs 不得全空")
            sys.exit(1)

    if c in ("M", "L"):
        discover = h.get("discover") or {}
        oq = discover.get("openQuestions") or []
        oq_len = len(oq) if isinstance(oq, list) else 0
        if oq_len >= 5:
            disp = spec.get("openQuestionDisposition") or []
            if not isinstance(disp, list) or len(disp) != oq_len:
                print(
                    FAIL
                    + f"discover 有 {oq_len} 条 openQuestions，"
                    + f"handoff.spec.openQuestionDisposition 须为等长数组（当前 {len(disp) if isinstance(disp, list) else 0}）"
                )
                sys.exit(1)
            normalized: list[dict] = []
            for i, item in enumerate(disp):
                norm = normalize_oq_disposition_item(item)
                if norm is None:
                    print(
                        FAIL
                        + f"openQuestionDisposition[{i}] 须为 {{disposition, note?}}，"
                        + "disposition 为 closed|deferred|spike|human"
                    )
                    sys.exit(1)
                normalized.append(norm)
            if normalized != disp:
                spec["openQuestionDisposition"] = normalized
                path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("spec 关卡通过。")
    sys.exit(0)


if __name__ == "__main__":
    main()