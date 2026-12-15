"""Release readiness gate (v2.2.3): defense in depth before release.

Exit 0 — safe to enter release (no plan / single wave / last wave complete).
Exit 1 — block release (onFailure fail); do not mutate handoff.
"""

import json
import pathlib
import sys

FAIL = "阻断：发布就绪关卡："
SPEC_SNAPSHOT = pathlib.Path(".agentflow/inputs/spec/handoff.json")
DESIGN_SNAPSHOT = pathlib.Path(".agentflow/inputs/design/handoff.json")


def wave_ids(plan: dict) -> list[str]:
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


def load_snapshot(path: pathlib.Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def delivery_plan(h: dict) -> dict | None:
    spec = h.get("spec")
    if not isinstance(spec, dict):
        return None
    plan = spec.get("deliveryPlan")
    return plan if isinstance(plan, dict) else None


def snapshot_multi_wave_plan() -> dict | None:
    snap = load_snapshot(SPEC_SNAPSHOT)
    if not snap:
        return None
    plan = delivery_plan(snap)
    if not plan:
        return None
    if len(wave_ids(plan)) <= 1:
        return None
    return plan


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


def build_complete(h: dict) -> bool:
    build = h.get("build") or {}
    st = str(build.get("status", "")).lower()
    return st in ("complete", "done", "passed", "succeeded")


def design_covers_plan(h: dict, plan: dict) -> bool:
    design = h.get("design") or {}
    waves = design.get("waves")
    if not isinstance(waves, list):
        return False
    design_ids = {
        str(w.get("id", "")).strip()
        for w in waves
        if isinstance(w, dict) and str(w.get("id", "")).strip()
    }
    return design_ids.issuperset(set(wave_ids(plan)))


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

    snap_plan = snapshot_multi_wave_plan()
    plan = delivery_plan(h)

    if not isinstance(plan, dict):
        if snap_plan is not None:
            print(
                FAIL
                + "根 handoff.json 缺少 deliveryPlan，但 spec 快照存在多波计划；"
                "禁止进入 release。请按各节点 skill 合并写回 handoff 后重试本关卡。"
            )
            sys.exit(1)
        if str(h.get("complexity", "")).upper() == "L":
            print(FAIL + "complexity=L 缺少 deliveryPlan，禁止 release。")
            sys.exit(1)
        print("发布就绪关卡通过：无 deliveryPlan。")
        sys.exit(0)

    ids = wave_ids(plan)
    if len(ids) <= 1:
        slice_single = str(h.get("slice") or ids[0] if ids else "").strip()
        check = h.get("check") or {}
        build = h.get("build") or {}
        check_wave = str(check.get("wave") or "").strip()
        build_wave = str(build.get("wave") or "").strip()
        if not check_wave or not build_wave:
            print(
                FAIL
                + "单波交付要求 handoff.check.wave 与 handoff.build.wave 非空且与 slice 一致。"
            )
            sys.exit(1)
        if slice_single and (check_wave != slice_single or build_wave != slice_single):
            print(
                FAIL
                + f"单波字段不一致：slice={slice_single!r}，check.wave={check_wave!r}，"
                f"build.wave={build_wave!r}。"
            )
            sys.exit(1)
        if not check_wave_passed(h):
            print(FAIL + "单波交付但 check 未 PASS（handoff.check 或 check.md 末行）")
            sys.exit(1)
        if not build_complete(h):
            print(FAIL + "单波交付但 handoff.build 未 complete")
            sys.exit(1)
        if not ac_ledger_entries(h):
            print(FAIL + "release 要求 handoff.acLedger 非空（check PASS 后写入）")
            sys.exit(1)
        if len(ids) > 0:
            ledger_issues = validate_full_delivery_ledger(h, plan)
        else:
            core_ids = {
                str(a.get("id", "")).strip()
                for a in (h.get("spec") or {}).get("acs") or []
                if isinstance(a, dict) and str(a.get("priority", "core")).lower() == "core"
            }
            core_ids.discard("")
            pseudo = {"waves": [{"id": slice_single or "wave-1", "acIds": sorted(core_ids)}]}
            ledger_issues = validate_full_delivery_ledger(h, pseudo)
        if ledger_issues:
            print(FAIL + "acLedger 未覆盖全部交付 AC：" + "; ".join(ledger_issues))
            sys.exit(1)
        print("发布就绪关卡通过：单波且本波 check/build 已完成。")
        sys.exit(0)

    if snap_plan is not None and not design_covers_plan(h, plan):
        snap_design = load_snapshot(DESIGN_SNAPSHOT)
        if snap_design and design_covers_plan(snap_design, plan):
            print(
                FAIL
                + "根 handoff 缺少完整 design.waves，但 design 快照仍有多波 touchpoints；"
                "禁止 release。请合并写回 handoff.design 后重试。"
            )
            sys.exit(1)

    slice_id = str(h.get("slice") or "").strip()
    if not slice_id or slice_id not in ids:
        print(FAIL + f"handoff.slice 无效或不在 deliveryPlan 中：{slice_id!r}")
        sys.exit(1)

    last_id = ids[-1]
    if slice_id != last_id:
        idx = ids.index(slice_id)
        tail = ids[idx + 1 :]
        print(
            FAIL
            + f"尚有未交付波次：当前 slice={slice_id!r}，末波应为 {last_id!r}；"
            f"待完成 {tail}。不得进入 release；请完成后续 prep-wave 与子 SOP 交付。"
        )
        sys.exit(1)

    check = h.get("check") or {}
    check_wave = str(check.get("wave") or "").strip()
    if not check_wave:
        print(
            FAIL
            + f"末波 {last_id!r} 要求 handoff.check.wave 非空且等于 slice={slice_id!r}。"
        )
        sys.exit(1)
    if check_wave != slice_id:
        print(
            FAIL
            + f"末波 {last_id!r} 但 handoff.check.wave={check_wave!r} 与 slice 不一致；"
            + "请完成本波 check 后再 release。"
        )
        sys.exit(1)
    if not check_wave_passed(h):
        print(FAIL + f"末波 {last_id!r} check 未 PASS，禁止 release。")
        sys.exit(1)

    build = h.get("build") or {}
    build_wave = str(build.get("wave") or "").strip()
    if not build_wave:
        print(
            FAIL
            + f"末波 {last_id!r} 要求 handoff.build.wave 非空且等于 slice={slice_id!r}。"
        )
        sys.exit(1)
    if build_wave != slice_id:
        print(
            FAIL
            + f"末波 {last_id!r} 但 handoff.build.wave={build_wave!r} 与 slice 不一致。"
        )
        sys.exit(1)
    if not build_complete(h):
        print(FAIL + f"末波 {last_id!r} handoff.build 未 complete，禁止 release。")
        sys.exit(1)

    if not ac_ledger_entries(h):
        print(FAIL + "多波末波 release 要求 handoff.acLedger 非空（各波 check PASS 后追加）")
        sys.exit(1)
    ledger_issues = validate_full_delivery_ledger(h, plan)
    if ledger_issues:
        print(FAIL + "acLedger 未覆盖 deliveryPlan 全部 AC：" + "; ".join(ledger_issues))
        sys.exit(1)

    print(f"发布就绪关卡通过：deliveryPlan 共 {len(ids)} 波，末波 {last_id!r} check/build/acLedger 已完成。")
    sys.exit(0)


if __name__ == "__main__":
    main()