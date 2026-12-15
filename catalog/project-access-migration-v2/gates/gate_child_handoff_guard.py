"""子 SOP 收尾：上游 handoff 未被删；本波或 skip 态合法。"""
import json
import pathlib
import sys

FAIL = "阻断：子流程收尾："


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

    for msg in handoff_upstream_delivery_intact(h):
        print(FAIL + msg)
        sys.exit(1)

    slice_id = str(h.get("slice") or "").strip()
    if implement_segment_short_circuit(h):
        build = h.get("build") or {}
        check = h.get("check") or {}
        if str(build.get("status", "")).lower() not in ("complete", "done", "passed", "succeeded"):
            print(FAIL + "跳过槽 handoff.build 未 complete")
            sys.exit(1)
        if str(check.get("status", "")).lower() not in ("pass", "passed", "done", "complete"):
            print(FAIL + "跳过槽 handoff.check 未 pass")
            sys.exit(1)
        print("子流程收尾通过：跳过槽。")
        sys.exit(0)

    if not slice_id:
        print(FAIL + "缺少 handoff.slice")
        sys.exit(1)
    check = h.get("check") or {}
    build = h.get("build") or {}
    if str(check.get("wave", "")).strip() != slice_id:
        print(FAIL + f"handoff.check.wave 与 slice={slice_id!r} 不一致")
        sys.exit(1)
    if str(build.get("wave", "")).strip() != slice_id:
        print(FAIL + f"handoff.build.wave 与 slice={slice_id!r} 不一致")
        sys.exit(1)
    if not check_wave_passed_for(h, slice_id):
        print(FAIL + f"波次 {slice_id!r} check 未 PASS")
        sys.exit(1)
    if str(build.get("status", "")).lower() not in ("complete", "done", "passed", "succeeded"):
        print(FAIL + f"波次 {slice_id!r} build 未 complete")
        sys.exit(1)

    print(f"子流程收尾通过：{slice_id!r}")
    sys.exit(0)


if __name__ == "__main__":
    main()