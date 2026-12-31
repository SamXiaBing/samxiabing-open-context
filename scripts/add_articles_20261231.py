# -*- coding: utf-8 -*-
"""2026-12-31 增量同步：10-28 之后已发表文章。

配图来源分三种（按文章 md 中图片出现顺序给出映射）：
  L:<文件名>  取 media/final 源目录里的本地原图（与公众号页一致的，分辨率更高）
  W:<nn>      取 .codely-cli/wx_imgs/<标题>/<nn>.*（从公众号文章页下载的已发布配图）
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migrate_from_final import SRC, ROOT, find_article_md  # noqa: E402

WX = ROOT / ".codely-cli" / "wx_imgs"
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")

NEW = [
    # (title, date, series, tier, images)
    ("座舱3D HMI场景：空调出风效果", "2026-10-28", "rendering", "articles",
     ["L:1.png", "L:fig_air_mesh.png", "L:fig_air_textures.png"]),
    ("智驾 SR 开发：按高度截取巡航轨迹，避开多层遮挡", "2026-10-29", "sr", "articles",
     ["L:fig_cruise_problem.png", "L:fig_cruise_solution.png", "L:fig_cruise_downhill.png"]),
    ("座舱3D HMI稳定性：假死检测与进程恢复", "2026-11-02", "stability", "articles",
     ["W:00"]),
    ("会议“戮”：车型项目外包，哪些交出去，哪些留下来", "2026-11-03", "drama", "local", []),
    ("座舱3D HMI场景：声场可视化", "2026-11-04", "rendering", "articles",
     ["W:00", "W:01", "W:02", "W:03", "W:04", "W:05", "W:06"]),
    ("智驾 SR 开发：演算出的天空", "2026-11-05", "sr", "articles",
     ["L:fig_sky_noon.png", "L:fig_sky_dusk.png", "L:fig_sky_night.png",
      "L:fig_sky_gradient.png", "L:fig_sky_sun.png", "L:fig_sky_colorspace.png"]),
    ("座舱3D HMI 框架：加载器子类与加载实现", "2026-11-06", "framework", "articles",
     ["W:00"]),
    ("座舱3D HMI稳定性：本地化时序竞争导致的开机 ANR", "2026-11-09", "stability", "articles", []),
    ("会议“戮”：不好看，是不好在哪里？", "2026-11-10", "drama", "local",
     ["L:fig_review_mountain.png", "W:01"]),
    ("座舱3D HMI特效：运动模式流光特效", "2026-11-11", "rendering", "articles",
     ["L:流光扫光.png", "L:mesh.png", "W:01"]),
    ("座舱3D HMI 框架：资源模块的接入层", "2026-11-13", "framework", "articles",
     ["W:00"]),
    ("从功能入口到能力编排：关于 AIOS 时代座舱软件演进的思考", "2026-11-25", "misc", "articles",
     ["W:00", "W:01", "W:02", "W:03", "W:04", "W:05", "W:06", "W:07", "W:08", "W:09", "W:10", "W:11", "W:12"]),
    ("当AI不再需要我们这样做3D", "2026-12-08", "misc", "articles",
     ["W:00", "W:01", "W:02", "W:03", "W:04", "W:05"]),
]


def wx_dir_for(title: str) -> Path:
    return WX / re.sub(r'[\\/:*?"<>|]', "_", title)[:60]


def find_wx(wxdir: Path, nn: str):
    for f in wxdir.iterdir():
        if f.name.startswith(nn + "."):
            return f
    return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    done = 0
    for title, date, series, tier, plan in NEW:
        src_dir = SRC / title
        if not src_dir.exists():
            # title 在 media/final 下不直接存在时，找同名目录
            hits = list(SRC.rglob(title))
            hits = [h for h in hits if h.is_dir()]
            if hits:
                src_dir = hits[0]
        if not src_dir.exists():
            print(f"[跳过] 源文件夹不存在: {title}")
            continue
        md, note = find_article_md(src_dir)
        if md is None:
            print(f"[跳过] {title}: {note}")
            continue
        dest_dir = ROOT / tier / series / title
        dest_dir.mkdir(parents=True, exist_ok=True)
        wxdir = wx_dir_for(title)

        text = md.read_text(encoding="utf-8", errors="replace")
        n_refs = len(IMG_RE.findall(text))
        if n_refs != len(plan):
            print(f"[跳过] {title}: md 里有 {n_refs} 个图片引用，映射给了 {len(plan)} 个")
            continue

        idx = 0

        def repl(m):
            nonlocal idx
            alt, url = m.group(1), m.group(2)
            p = plan[idx]
            idx += 1
            if p.startswith("L:"):
                name = p[2:]
                shutil.copy2(src_dir / name, dest_dir / name)
                return f"![{alt}](./{name})"
            nn = p[2:]
            src = find_wx(wxdir, nn)
            if src is None:
                print(f"   [WARN] {title}: 缺 wx 图 {nn}")
                return m.group(0)
            name = f"图{idx}.{src.suffix.lstrip('.')}"
            shutil.copy2(src, dest_dir / name)
            return f"![{alt}](./{name})"

        new_text = IMG_RE.sub(repl, text)
        visibility = "public" if tier == "articles" else "local"
        fm = (f'---\ntitle: "{title}"\ndate: {date}\nseries: {series}\nno: \n'
              f'status: published\nvisibility: {visibility}\nwechat_url: ""\n---\n\n')
        (dest_dir / md.name).write_text(fm + new_text, encoding="utf-8")
        done += 1
        print(f"[入库 {done:2d}] {tier}/{series}/{title[:40]}  imgs={idx}/{n_refs}")

    print(f"\n共入库 {done}/{len(NEW)} 篇")


if __name__ == "__main__":
    main()
