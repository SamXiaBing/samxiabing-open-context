# -*- coding: utf-8 -*-
"""2026-12-31 增量同步（第二批）：I_待核对 里 5 篇已确认发布日期的文章。

配图映射按 md 中图片出现顺序给出：
  ("L", 相对源目录的路径)  复制本地图并改相对路径
  ("N", None)              图已不可得（get-notes 外链 403、本地也没有）→ 写「配图见公众号原文」
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migrate_from_final import SRC, ROOT, find_article_md  # noqa: E402

SRC_ROOT = SRC / "I_待核对"
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
NOTE = "*[配图见公众号原文]*"

# (公众号标题, 源文件夹名, date, series, tier, images)
NEW = [
    ("1.4 MB 的 3D 世界：AI 时代的程序化内容生产", "1.4 MB 的 3D 世界：AI 时代的程序化内容生产",
     "2026-11-18", "misc", "articles",
     [("L", "assets/06_harbor_altview.png"), ("L", "assets/02_title_menu.png"),
      ("L", "assets/fig_03_render_pipeline.png"), ("L", "assets/fig_02_architecture.png"),
      ("L", "assets/gif_fx.gif"), ("L", "assets/04_weapon_viewmodel.png"),
      ("L", "assets/gif_mats.gif")]),
    ("闪现的桌面：座舱应用切换中的透底问题", "闪现的车模桌面：座舱应用切换中的透底问题",
     "2026-12-02", "misc", "articles",
     [("L", "车模桌面.png"), ("L", "image.png"), ("L", "切换时的关系.png"),
      ("L", "切换的风险2.png"), ("L", "a_sleek_futuristic_ui_infographic_on_a_dark_deep.png")]),
    ("换个角度看座舱：评价体系带来的思考", "换个角度看座舱：评价体系带来的思考",
     "2026-12-15", "misc", "articles",
     [("L", "images/01_座舱评价体系图.png"), ("L", "images/02_HMI权重案例渲染图.png"),
      ("L", "images/03_AgentOS渲染图.png")]),
    ("AI游戏开发论坛的见闻与思考：得知道想要什么", "AI游戏开发论坛的见闻与思考：得知道想要什么",
     "2026-12-22", "misc", "articles",
     [("N", None), ("N", None), ("N", None), ("N", None), ("N", None)]),
    ("AI游戏开发Workshop：一次现场体验与技术观察", "AI游戏开发Workshop：一次现场体验与技术观察",
     "2026-12-28", "misc", "articles",
     [("L", "images/1 现场.png"), ("L", "images/2 PPT.png"), ("L", "images/3 一船.png"),
      ("L", "images/4 花间.png"), ("L", "images/5 余拍.png")]),
]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    done = 0
    for title, src_name, date, series, tier, plan in NEW:
        src_dir = SRC_ROOT / src_name
        if not src_dir.exists():
            print(f"[跳过] 源目录不存在: {src_dir}")
            continue
        md, note = find_article_md(src_dir)
        if md is None:
            print(f"[跳过] {title}: {note}")
            continue
        text = md.read_text(encoding="utf-8", errors="replace")
        n_refs = len(IMG_RE.findall(text))
        if n_refs != len(plan):
            print(f"[跳过] {title}: md 里 {n_refs} 个图片引用，映射 {len(plan)} 个")
            continue
        dest_dir = ROOT / tier / series / title
        dest_dir.mkdir(parents=True, exist_ok=True)
        idx = 0

        def repl(m):
            nonlocal idx
            alt, url = m.group(1), m.group(2)
            kind, rel = plan[idx]
            idx += 1
            if kind == "N":
                return NOTE
            src = src_dir / Path(rel.replace("/", "\\"))
            if not src.exists():
                print(f"   [WARN] {title}: 缺本地图 {rel}")
                return NOTE
            name = src.name
            shutil.copy2(src, dest_dir / name)
            return f"![{alt}](./{name})"

        new_text = IMG_RE.sub(repl, text)
        visibility = "public" if tier == "articles" else "local"
        fm = (f'---\ntitle: "{title}"\ndate: {date}\nseries: {series}\nno: \n'
              f'status: published\nvisibility: {visibility}\nwechat_url: ""\n---\n\n')
        (dest_dir / (title + ".md")).write_text(fm + new_text, encoding="utf-8")
        done += 1
        print(f"[入库 {done:2d}] {tier}/{series}/{title[:44]}  imgs={idx}/{n_refs}")

    print(f"\n共入库 {done}/{len(NEW)} 篇")


if __name__ == "__main__":
    main()
