"""把京华老宋体切成两个网页字体子集，并写出 web/css/paper-fonts.css。

前端零 CDN，中文字体必须自托管；完整 TTF 有 37MB，所以只切网页用得到的字：
- kinghwa-core.woff2：web/data 全部 JSON、web/js/paper 与 index.html 里出现的字（加上传入的额外文件），首屏预加载；
- kinghwa-ext.woff2：GB2312 一级字与常用符号里 core 没有的字。每日新闻带来新字时浏览器按 unicode-range 按需再取。
两者都不收 U+0100 以下的字符，拉丁字母和数字交给 Old Standard TT。

源字体不进仓库，从 npm 包 @fontpkg/king-hwa-old-song@2.002.0 取 京華老宋体v2.002.ttf。
用法（本机，fontTools 和 brotli 在 ~/.venvs/main）：
  ~/.venvs/main/bin/python -I deploy/subset-fonts.py /path/京華老宋体v2.002.ttf [线上 latest.json 等额外文件 ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
FONTS = WEB / "fonts"
CSS = WEB / "css" / "paper-fonts.css"
LATIN = "U+0000-00FF,U+2013,U+2212"


def strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for k, v in node.items() for s in (*strings(k), *strings(v))]
    if isinstance(node, list):
        return [s for v in node for s in strings(v)]
    return []


def chars_of(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        text = "".join(strings(json.loads(text)))
    return set(text)


def gb2312(rows: range) -> set[str]:
    out: set[str] = set()
    for hi in rows:
        for lo in range(0xA1, 0xFF):
            try:
                out.add(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def ranges(cps: list[int]) -> str:
    parts: list[str] = []
    start = prev = cps[0]
    for cp in cps[1:] + [-1]:
        if cp == prev + 1:
            prev = cp
            continue
        parts.append(f"U+{start:X}" if start == prev else f"U+{start:X}-{prev:X}")
        start = prev = cp
    return ",".join(parts)


def cut(src: Path, cps: list[int], out: Path) -> None:
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.hinting = False
    opts.desubroutinize = True
    opts.name_IDs = ["*"]  # 保留版权与授权说明
    opts.name_languages = ["*"]
    opts.name_legacy = True
    opts.notdef_outline = True
    font = TTFont(src)
    sub = subset.Subsetter(options=opts)
    sub.populate(unicodes=cps)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(out)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    extras = [Path(p) for p in sys.argv[2:]]
    cmap = set(TTFont(src, lazy=True).getBestCmap())

    files = [*sorted((WEB / "data").rglob("*.json")), *sorted((WEB / "js" / "paper").glob("*.js")), WEB / "index.html", *extras]
    used: set[str] = set()
    for f in files:
        used |= chars_of(f)
    core = sorted(cp for cp in {ord(c) for c in used} if cp >= 0x100 and cp in cmap)
    common = {ord(c) for c in gb2312(range(0xA1, 0xAA)) | gb2312(range(0xB0, 0xD8))}
    ext = sorted(cp for cp in common - set(core) if cp >= 0x100 and cp in cmap)

    cut(src, core, FONTS / "kinghwa-core.woff2")
    cut(src, ext, FONTS / "kinghwa-ext.woff2")

    face = '@font-face{{font-family:"{fam}";font-style:{st};font-weight:{wt};font-display:swap;src:url("../fonts/{file}") format("woff2");unicode-range:{rng}}}'
    CSS.write_text(
        "/* 由 deploy/subset-fonts.py 生成，勿手改。京华老宋体（作者声明可免费商用、可网页嵌入）切成 core/ext 两个子集；\n"
        "   Old Standard TT（OFL）与 Special Elite（Apache 2.0）只管拉丁字符。 */\n"
        + "\n".join(
            [
                face.format(fam="OldStd", st="normal", wt=400, file="oldstd-400.woff2", rng=LATIN),
                face.format(fam="OldStd", st="normal", wt=700, file="oldstd-700.woff2", rng=LATIN),
                face.format(fam="OldStd", st="italic", wt=400, file="oldstd-italic-400.woff2", rng=LATIN),
                face.format(fam="Elite", st="normal", wt=400, file="elite-400.woff2", rng=LATIN),
                face.format(fam="KingHwa", st="normal", wt=400, file="kinghwa-core.woff2", rng=ranges(core)),
                face.format(fam="KingHwa", st="normal", wt=400, file="kinghwa-ext.woff2", rng=ranges(ext)),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    for f in ("kinghwa-core.woff2", "kinghwa-ext.woff2"):
        print(f"{f}: {(FONTS / f).stat().st_size / 1024:.0f} KB")
    print(f"core {len(core)} 字，ext {len(ext)} 字，读取 {len(files)} 个文件")


if __name__ == "__main__":
    main()
