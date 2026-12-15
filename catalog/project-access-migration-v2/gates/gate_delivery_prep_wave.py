"""Parent-run script before delivery child SOP; WAVE_SLOT (1..4) injected by apply."""
import json
import pathlib
import sys

WAVE_SLOT = 1

FAIL = "阻断：交付准备："


def fail(msg: str) -> None:
    print(FAIL + f"槽{WAVE_SLOT}：" + msg)
    sys.exit(1)


def main() -> None:
    path = pathlib.Path("handoff.json")
    if not path.is_file():
        fail("缺少 handoff.json")
    try:
        h = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail("handoff.json 无法解析：" + str(exc))

    slot_n = int(WAVE_SLOT)
    if slot_n < 1 or slot_n > MAX_DELIVERY_PLAN_WAVES:
        fail(f"WAVE_SLOT 非法（允许 1..{MAX_DELIVERY_PLAN_WAVES}）：{slot_n!r}")

    ids = ordered_wave_ids(h)
    if not ids:
        fail("缺少 deliveryPlan.waves")

    plan = delivery_plan_dict(h) or {}

    if slot_n == 1:
        h["acLedger"] = []

    if slot_n > len(ids):
        ref = ids[-1]
        reason = f"plan 共 {len(ids)} 波，槽 {slot_n} 跳过"
        apply_delivery_slot_skip(h, ref, reason)
        path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"交付准备：槽 {slot_n} 跳过（slice={ref!r}）")
        sys.exit(0)

    if slot_n > 1:
        prev_id = ids[slot_n - 2]
        check_wave = str((h.get("check") or {}).get("wave", "")).strip()
        if check_wave != prev_id:
            fail(
                f"handoff.check.wave={check_wave!r} 与上一波 {prev_id!r} 不一致，不能进入槽 {slot_n}"
            )
        if not check_wave_passed_for(h, prev_id):
            fail(f"上一波 {prev_id!r} 尚未 check PASS，不能进入槽 {slot_n}")
        prev_ac = ac_ids_for_plan_wave(plan, prev_id)
        ledger_issues = validate_wave_ledger(h, prev_id, prev_ac)
        if ledger_issues:
            fail(
                f"上一波 {prev_id!r} acLedger 未满足条件："
                + "; ".join(ledger_issues)
            )

    wave_id = ids[slot_n - 1]
    h["slice"] = wave_id
    promote_slice_ac_priorities(h, wave_id)
    set_implement_segment(
        h,
        slot=wave_id,
        skip=False,
        short_circuit=False,
        reason=f"交付子 SOP 第 {slot_n} 槽",
    )
    reset_wave_build_check(
        h, wave_id, f"交付槽 {wave_id}（第 {slot_n}/{len(ids)} 波）：待本波实现与评审。"
    )
    path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"交付准备通过：slice={wave_id!r}，即将进入第 {slot_n} 段子 SOP。")
    sys.exit(0)


if __name__ == "__main__":
    main()