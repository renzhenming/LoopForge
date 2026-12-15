import json
import pathlib
import sys

FAIL = "阻断：discover 关卡："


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
    c = str(h.get("complexity", "")).upper()
    if c not in ("M", "L"):
        print(FAIL + "L 流程 discover 要求 complexity 为 M 或 L，当前为 " + repr(c))
        sys.exit(1)
    d = h.get("discover")
    if not isinstance(d, dict):
        print(FAIL + "缺少 discover 段")
        sys.exit(1)
    eps = d.get("entrypoints")
    if not isinstance(eps, list) or not eps:
        print(FAIL + "entrypoints 必须为非空数组")
        sys.exit(1)
    chain = d.get("callChain")
    if not isinstance(chain, list):
        print(FAIL + "callChain 必须为数组")
        sys.exit(1)
    open_q = d.get("openQuestions") or []
    if len(chain) < 3 and not open_q:
        print(FAIL + "callChain 少于 3 步时必须填写 openQuestions 说明原因")
        sys.exit(1)
    verdict = str(d.get("depsVerdict", "")).upper()
    if verdict == "BLOCKED":
        print(FAIL + "depsVerdict=BLOCKED，停止推进")
        sys.exit(1)
    chain_len = len(chain) if isinstance(chain, list) else 0
    oq = d.get("openQuestions") or []
    oq_len = len(oq) if isinstance(oq, list) else 0
    if c == "L" and verdict == "INCONCLUSIVE" and oq_len < 1:
        print(FAIL + "complexity=L 且 depsVerdict=INCONCLUSIVE 时 openQuestions 不得为空")
        sys.exit(1)
    text_blob = json.dumps(d, ensure_ascii=False).lower()
    cross_module = any(
        k in text_blob
        for k in (
            "pdf",
            "渲染",
            "导出",
            "dataexchange",
            "pdfcreator",
            "polylinemeasure",
            "三角",
            "字体",
        )
    )
    must_l = (
        chain_len >= 8
        or oq_len >= 5
        or cross_module
        or str(d.get("migrationScope", "")).lower() in ("multi", "l", "large")
    )
    if must_l and c == "M":
        print(
            FAIL
            + "complexity 应为 L（长链路/多 openQuestions/跨模块 PDF·渲染·导出等）；"
            + "请改 handoff.complexity=L 或收窄范围"
        )
        sys.exit(1)
    if not pathlib.Path("discover.md").is_file():
        print(FAIL + "缺少 discover.md")
        sys.exit(1)
    print("discover 关卡通过。")
    sys.exit(0)


if __name__ == "__main__":
    main()