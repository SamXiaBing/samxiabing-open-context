# -*- coding: utf-8 -*-
"""2026-10-30 增量同步：23 篇（截止 10-27 AssetLoaderPool）。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migrate_from_final import SRC, ROOT, find_article_md, rewrite_images  # noqa: E402

NEW = [
    ("座舱3D HMI场景：金属感的另一半，藏在布光里", "2026-09-15", "rendering", "articles"),
    ("座舱3D HMI材质：座椅的四副面孔——皮质、灰白、虚化与光带", "2026-09-15", "rendering", "articles"),
    ("会议“戮”：谁来背这个绩效？", "2026-09-20", "drama", "local"),
    ("座舱3D HMI场景：车模桌面场景光源的四个层面", "2026-09-21", "rendering", "articles"),
    ("智驾 SR 开发：流动的道路虚线", "2026-09-22", "sr", "articles"),
    ("座舱3D HMI 框架：Model 数据注册与 Query 查询机制", "2026-09-23", "framework", "articles"),
    ("会议“戮”：组内关门协定", "2026-09-28", "drama", "local"),
    ("座舱3D HMI材质：SR 感知车辆车漆材质", "2026-09-28", "carpaint", "articles"),
    ("座舱3D HMI 开发框架：Controller 的职责与规整", "2026-09-29", "framework", "articles"),
    ("智驾 SR 开发：SR 地面的动态下沉方案", "2026-09-29", "sr", "articles"),
    ("会议“戮”：小窗口，大架构", "2026-10-09", "drama", "local"),
    ("座舱3D HMI材质：座椅调节的材质状态", "2026-10-10", "rendering", "articles"),
    ("智驾 SR 开发：不用补间库的车身部件动画", "2026-10-12", "sr", "articles"),
    ("座舱3D HMI 框架：Resource 资源加载的池化与归还", "2026-10-13", "framework", "articles"),
    ("座舱3D HMI 框架：资源管理模块的入口", "2026-10-16", "framework", "articles"),
    ("座舱3D HMI性能：从后台内存泄漏到通信机制改造", "2026-10-19", "perf", "articles"),
    ("会议“戮”：门都对不齐", "2026-10-20", "drama", "local"),
    ("座舱3D HMI材质：座椅舒适功能特效", "2026-10-21", "rendering", "articles"),
    ("智驾 SR 开发：绕圈路段在轨迹线上的识别与裁剪", "2026-10-22", "sr", "articles"),
    ("座舱3D HMI 框架：AssetLoaderBase 加载器", "2026-10-23", "framework", "articles"),
    ("座舱3D HMI性能：应用冷启超标的耗时点", "2026-10-26", "perf", "articles"),
    ("会议“戮”：一个枚举，两种语义", "2026-10-27", "drama", "local"),
    ("座舱3D HMI 框架：AssetLoaderPool 的缓存与释放", "2026-10-27", "framework", "articles"),
]

CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    done = 0
    for title, date, series, tier in NEW:
        src_dir = SRC / title
        if not src_dir.exists():
            print(f"[跳过] 源文件夹不存在: {title}")
            continue
        md, note = find_article_md(src_dir)
        if md is None:
            print(f"[跳过] {title}: {note}")
            continue
        dest_dir = ROOT / tier / series / title
        dest_dir.mkdir(parents=True, exist_ok=True)
        report = {"img_matched": 0, "img_downloaded": 0, "img_local": 0, "broken": []}
        text = md.read_text(encoding="utf-8", errors="replace")
        text = rewrite_images(text, src_dir, dest_dir, report, {"left": 8})
        no_m = re.search(r"[（(]([一二三四五六七八九十]{1,2})[）)]", title)
        no = str(CN[no_m.group(1)]) if no_m else ""
        visibility = "public" if tier == "articles" else "local"
        fm = (f"---\ntitle: \"{title}\"\ndate: {date}\nseries: {series}\nno: {no}\n"
              f"status: published\nvisibility: {visibility}\nwechat_url: \"\"\n---\n\n")
        (dest_dir / md.name).write_text(fm + text, encoding="utf-8")
        done += 1
        print(f"[入库] {tier}/{series}/{title[:34]}  broken={len(report['broken'])}")
    print(f"\n共入库 {done}/{len(NEW)} 篇")


if __name__ == "__main__":
    main()
