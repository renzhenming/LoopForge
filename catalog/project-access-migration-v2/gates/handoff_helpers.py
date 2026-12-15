"""Shared handoff helpers for v2 script gates (prepended to gate_*.py at install)."""

from __future__ import annotations

import pathlib

ALLOWED_LEDGER_STATUS = frozenset({"pass", "verify_later"})
VALID_OQ_DISPOSITION = frozenset({"closed", "deferred", "spike", "human"})
# 与 catalog/project-access-migration-v2/delivery_config.json maxDeliverySlots 一致；apply 会自动同步。
MAX_DELIVERY_PLAN_WAVES = 4


def discover_open_questions(h: dict) -> list:
    discover = h.get("discover")
    if not isinstance(discover, dict):
        return []
    oq = discover.get("openQuestions") or []
    return oq if isinstance(oq, list) else []


def wave_ids_from_plan(plan: dict) -> list[str]:
    waves = plan.get("waves")
    if not isinstance(waves, list):
        return []
    out: list[str] = []
    for w in waves:
        if isinstance(w, dict):
            wid = str(w.get("id", "")).strip()
            if wid:
                out.append(wid)
    return out


def ac_ids_for_plan_wave(plan: dict, wave_id: str) -> set[str]:
    for w in plan.get("waves") or []:
        if not isinstance(w, dict):
            continue
        if str(w.get("id", "")).strip() != wave_id:
            continue
        ids = w.get("acIds") or []
        if isinstance(ids, list):
            return {str(x).strip() for x in ids if str(x).strip()}
    return set()


def all_delivery_ac_ids(plan: dict) -> set[str]:
    out: set[str] = set()
    for wid in wave_ids_from_plan(plan):
        out |= ac_ids_for_plan_wave(plan, wid)
    return out


def ac_ledger_entries(h: dict) -> list[dict]:
    ledger = h.get("acLedger")
    if not isinstance(ledger, list):
        return []
    return [e for e in ledger if isinstance(e, dict)]


def ledger_status_for(h: dict, wave_id: str, ac_id: str) -> str | None:
    for e in ac_ledger_entries(h):
        if str(e.get("wave", "")).strip() != wave_id:
            continue
        if str(e.get("acId", "")).strip() != ac_id:
            continue
        st = str(e.get("status", "")).strip().lower()
        return st if st else None
    return None


def best_ledger_status_for_ac(h: dict, ac_id: str) -> str | None:
    """Latest acceptable status for an acId across waves (last entry wins)."""
    found: str | None = None
    for e in ac_ledger_entries(h):
        if str(e.get("acId", "")).strip() != ac_id:
            continue
        found = str(e.get("status", "")).strip().lower() or found
    return found


def validate_wave_ledger(h: dict, wave_id: str, ac_ids: set[str]) -> list[str]:
    problems: list[str] = []
    for ac_id in sorted(ac_ids):
        st = ledger_status_for(h, wave_id, ac_id)
        if st is None:
            problems.append(f"{wave_id}/{ac_id} 无 acLedger 记录")
        elif st not in ALLOWED_LEDGER_STATUS:
            problems.append(f"{wave_id}/{ac_id} 状态为 {st!r}（须 pass 或 verify_later）")
    return problems


def validate_full_delivery_ledger(h: dict, plan: dict) -> list[str]:
    problems: list[str] = []
    for ac_id in sorted(all_delivery_ac_ids(plan)):
        st = best_ledger_status_for_ac(h, ac_id)
        if st is None:
            problems.append(f"{ac_id} 无 acLedger 记录")
        elif st not in ALLOWED_LEDGER_STATUS:
            problems.append(f"{ac_id} 末态为 {st!r}（须 pass 或 verify_later）")
    return problems


def spec_ac_by_id(h: dict, ac_id: str) -> dict | None:
    spec = h.get("spec") or {}
    for ac in spec.get("acs") or []:
        if isinstance(ac, dict) and str(ac.get("id", "")).strip() == ac_id:
            return ac
    return None


def spec_ac_text_by_id(h: dict, ac_id: str) -> str:
    ac = spec_ac_by_id(h, ac_id)
    return str(ac.get("text", "")) if ac else ""


def supplementary_ac_touchpoint_richness(tps: list, ac_id: str = "AC-5") -> tuple[int, int]:
    """Return (distinct_files, distinct_symbols) for touchpoints covering ac_id."""
    files: set[str] = set()
    symbols: set[str] = set()
    for tp in tps:
        if not isinstance(tp, dict):
            continue
        ac_ids = tp.get("acIds")
        if ac_ids is None:
            one = tp.get("acId")
            ac_ids = [one] if one else []
        if isinstance(ac_ids, str):
            ac_ids = [ac_ids]
        if ac_id not in {str(x).strip() for x in ac_ids or []}:
            continue
        for f in tp.get("files") or []:
            if isinstance(f, str) and f.strip():
                files.add(f.strip())
        for s in tp.get("symbols") or []:
            if isinstance(s, str) and s.strip():
                symbols.add(s.strip())
    return len(files), len(symbols)


def delivery_plan_dict(h: dict) -> dict | None:
    spec = h.get("spec")
    if not isinstance(spec, dict):
        return None
    plan = spec.get("deliveryPlan")
    return plan if isinstance(plan, dict) else None


def ordered_wave_ids(h: dict) -> list[str]:
    plan = delivery_plan_dict(h)
    if not plan:
        return []
    return wave_ids_from_plan(plan)


def check_wave_passed(h: dict) -> bool:
    check = h.get("check") or {}
    st = str(check.get("status", "")).lower()
    if st in ("rework", "fail", "failed", "rejected"):
        return False
    if st in ("pass", "passed", "done", "complete", "succeeded"):
        return True
    md = pathlib.Path("check.md")
    if not md.is_file():
        return False
    lines = [ln.strip() for ln in md.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return False
    return lines[-1].upper() == "PASS"


def check_wave_passed_for(h: dict, wave_id: str) -> bool:
    wave_id = str(wave_id or "").strip()
    if not wave_id:
        return False
    check = h.get("check") or {}
    if str(check.get("wave", "")).strip() != wave_id:
        return False
    return check_wave_passed(h)


def handoff_upstream_delivery_intact(h: dict) -> list[str]:
    """Return human-readable problems if spec/delivery plan or design waves were dropped."""
    problems: list[str] = []
    spec = h.get("spec")
    if not isinstance(spec, dict):
        problems.append("缺少 handoff.spec")
        return problems
    plan = delivery_plan_dict(h)
    if not plan:
        problems.append("缺少 handoff.spec.deliveryPlan")
        return problems
    ids = ordered_wave_ids(h)
    if not ids:
        problems.append("deliveryPlan.waves 为空")
        return problems
    if len(ids) <= 1:
        return problems
    design = h.get("design")
    if not isinstance(design, dict):
        problems.append("多波交付缺少 handoff.design")
        return problems
    waves = design.get("waves")
    if not isinstance(waves, list) or not waves:
        problems.append("多波交付缺少 handoff.design.waves")
    return problems


def promote_slice_ac_priorities(h: dict, wave_id: str) -> None:
    plan = delivery_plan_dict(h)
    if not plan:
        return
    next_ac = ac_ids_for_plan_wave(plan, wave_id)
    spec = h.get("spec")
    if not isinstance(spec, dict):
        return
    acs = spec.get("acs")
    if not isinstance(acs, list):
        return
    for ac in acs:
        if not isinstance(ac, dict):
            continue
        ac_id = str(ac.get("id", "")).strip()
        if not ac_id:
            continue
        if ac_id in next_ac:
            ac["priority"] = "core"
        elif str(ac.get("priority", "")).lower() == "core" and ac_id not in next_ac:
            ac["priority"] = "deferred"


def reset_wave_build_check(h: dict, wave_id: str, note: str) -> None:
    h["build"] = {
        "status": "pending",
        "wave": wave_id,
        "note": note,
    }
    h["check"] = {
        "status": "pending",
        "wave": wave_id,
        "note": note,
    }
    h.pop("release", None)


def set_implement_segment(
    h: dict, *, slot: str, skip: bool = False, short_circuit: bool = False, reason: str = ""
) -> None:
    h["implementSegment"] = {
        "slot": slot,
        "skip": skip,
        "shortCircuit": short_circuit,
        "reason": reason.strip(),
    }


def implement_segment_short_circuit(h: dict) -> bool:
    seg = h.get("implementSegment")
    if not isinstance(seg, dict):
        return False
    return bool(seg.get("skip")) or bool(seg.get("shortCircuit"))


def write_skip_delivery_md(wave_id: str) -> None:
    pathlib.Path("check.md").write_text(
        "# check\n\n交付槽跳过。\n\nPASS\n",
        encoding="utf-8",
    )
    pathlib.Path("change.md").write_text(
        f"# change\n\n## {wave_id}\n\n（本槽跳过。）\n",
        encoding="utf-8",
    )


def apply_delivery_slot_skip(h: dict, wave_id: str, reason: str) -> None:
    """机读跳过本交付槽（prep 或子 SOP 入口调用）。"""
    set_implement_segment(
        h, slot=wave_id, skip=True, short_circuit=True, reason=reason.strip()
    )
    h["slice"] = wave_id
    h["build"] = {
        "status": "complete",
        "wave": wave_id,
        "note": reason,
        "commits": [],
        "acEvidence": [],
        "commandsRun": [],
    }
    h["check"] = {"status": "pass", "wave": wave_id, "note": reason}
    write_skip_delivery_md(wave_id)


def evidence_path_line_ok(evidence: str) -> bool:
    ev = str(evidence or "").strip()
    if ":" not in ev:
        return True
    head, _, tail = ev.rpartition(":")
    if "/" not in head:
        return True
    try:
        line_no = int(tail)
    except ValueError:
        return False
    p = pathlib.Path(head)
    if not p.is_file():
        alt = pathlib.Path("main") / head.lstrip("/")
        p = alt if alt.is_file() else p
    if not p.is_file():
        return False
    try:
        n = sum(1 for _ in p.open(encoding="utf-8", errors="replace"))
    except OSError:
        return False
    return 1 <= line_no <= max(1, n)

# End of handoff_helpers (keep trailing newline for gate script concat).