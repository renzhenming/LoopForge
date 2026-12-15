"""子 SOP 入口：校验 implementSegment；跳过槽写机读态。"""
import json
import pathlib
import sys

FAIL = "阻断：交付入口："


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

    seg = h.get("implementSegment")
    if not isinstance(seg, dict):
        print(FAIL + "缺少 implementSegment（由 prep-wave 写入）")
        sys.exit(1)

    slot = str(seg.get("slot", "")).strip()
    if not slot:
        print(FAIL + "implementSegment.slot 为空")
        sys.exit(1)

    if implement_segment_short_circuit(h):
        reason = str(seg.get("reason", "")).strip() or "交付槽跳过"
        apply_delivery_slot_skip(h, slot, reason)
        path.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"交付入口：跳过 {slot!r}")
        sys.exit(0)

    slice_id = str(h.get("slice") or "").strip()
    if slice_id != slot:
        print(FAIL + f"slice={slice_id!r} 与 slot={slot!r} 不一致")
        sys.exit(1)

    build = h.get("build") or {}
    st = str(build.get("status", "")).lower()
    if st not in ("pending", "") and str(build.get("wave", "")).strip() != slot:
        print(FAIL + "build.wave 与本槽不一致")
        sys.exit(1)

    print(f"交付入口：{slot!r} → build/check")
    sys.exit(0)


if __name__ == "__main__":
    main()