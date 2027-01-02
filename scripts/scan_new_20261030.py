# -*- coding: utf-8 -*-
"""扫描 media/final 中未入库的文章文件夹，标注 mtime、系列分类、疑似冗余。"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("MEDIA_FINAL", str(ROOT.parent / "media" / "final")))


def norm(s: str) -> str:
    s = s.lower().replace("some/ip", "someip")
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", s)


def classify(name: str):
    if name.startswith("会议"):
        return "drama"
    if re.search(r"[（(]case-\d+[）)]", name):
        return "perf"
    if "车漆" in name:
        return "carpaint"
    if name.startswith("座舱3D HMI场景") or name.startswith("座舱3D HMI材质"):
        return "rendering"
    if name.startswith("座舱3D HMI性能"):
        return "perf"
    if name.startswith("座舱3D HMI稳定性"):
        return "stability"
    if "本地化" in name:
        return "localization"
    if "框架" in name:
        return "framework"
    if "工具链" in name or name.startswith("Unity编辑器小工具") or "数据回放" in name:
        return "tools"
    if name.startswith(("智驾 SR", "智驾SR", "车机智驾", "车载智驾")):
        return "sr"
    return "misc"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    known = {}
    for line in (ROOT / "catalog.local.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            known[norm(r["title"])] = r
    new = []
    for d in sorted(SRC.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        mds = [m for m in d.glob("*.md") if not m.name.startswith("~")]
        if not mds:
            continue
        n = norm(d.name)
        if n in known:
            continue
        mt = datetime.fromtimestamp(max(m.stat().st_mtime for m in mds)).strftime("%Y-%m-%d")
        new.append({"title": d.name, "mtime": mt, "series": classify(d.name),
                    "md": mds[0].name, "md_count": len(mds)})
    print(f"未入库文件夹 {len(new)} 个（按 mtime 排序）：")
    for r in sorted(new, key=lambda x: x["mtime"]):
        extra = f"  [多md:{r['md_count']}]" if r["md_count"] > 1 else ""
        print(f"  {r['mtime']}  {r['series']:12s} {r['title']}{extra}")
    # 冗余检测：新文件夹之间 norm 完全相同（不可能，norm 相同会被去重）或互为包含
    print("\n疑似标题近似（新文件夹 vs 新文件夹/库内）：")
    all_titles = [(norm(r["title"]), r["title"], "new") for r in new] + \
                 [(k, v["title"], "corpus") for k, v in known.items()]
    for i, (n1, t1, s1) in enumerate(all_titles):
        for n2, t2, s2 in all_titles[i + 1:]:
            if n1 != n2 and (n1 in n2 or n2 in n1) and min(len(n1), len(n2)) >= 8:
                print(f"  [{s1}] {t1}\n  [{s2}] {t2}\n")


if __name__ == "__main__":
    main()
