#!/usr/bin/env python3
"""Gera assets/panel-stats.svg: um unico SVG com titulo + 3 cards de stats.

Baixa os cards (github-readme-stats e streak-stats), isola ids/classes/keyframes
de cada um com um prefixo proprio e os embute como <svg> aninhados sobre um fundo
continuo (#0a0f1c). Se qualquer download falhar, sai com erro sem tocar no arquivo
existente. So usa a biblioteca padrao.
"""
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

USER = "davisantanadev"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "panel-stats.svg")

W = 1200
PAD = 16
GAP = 16
SCALE = 1.5
STREAK_SCALE = 1.8
TITLE_SCALE = 1.25
BG = "#0a0f1c"
TITLE_H = int(56 * TITLE_SCALE)

STATS_BASE = (
    "https://github-readme-stats.vercel.app/api?username=%s&show_icons=true&hide_border=true"
    "&bg_color=0a0f1c&title_color=58a6ff&icon_color=2f81f7&text_color=e6edf3" % USER
)
URLS = {
    # a instancia publica costuma falhar com include_all_commits; o segundo item e o fallback
    "stats": [STATS_BASE + "&include_all_commits=true", STATS_BASE],
    "langs": [
        "https://github-readme-stats.vercel.app/api/top-langs/?username=%s&layout=compact"
        "&hide_border=true&bg_color=0a0f1c&title_color=58a6ff&text_color=e6edf3" % USER
    ],
    "streak": [
        "https://streak-stats.demolab.com?user=%s&hide_border=true&background=0A0F1C&ring=2F81F7"
        "&fire=7DD3FC&currStreakLabel=58A6FF&sideLabels=E6EDF3&currStreakNum=E6EDF3"
        "&sideNums=E6EDF3&dates=8B949E" % USER
    ],
}


def fetch(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "stats-panel-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8")
            if "<svg" not in text:
                raise ValueError("resposta nao e SVG")
            if re.search(r"went wrong|Could not fetch", text, re.I):
                raise ValueError("card retornou mensagem de erro")
            ET.fromstring(text.strip())
            return text.strip()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("%s -> %s" % (url[:70], last))


def get_card(name):
    errs = []
    for url in URLS[name]:
        try:
            return fetch(url)
        except RuntimeError as e:
            errs.append(str(e))
    raise RuntimeError("falha ao baixar card '%s': %s" % (name, "; ".join(errs)))


def split_card(svg):
    m = re.search(r"<svg\b([^>]*)>", svg, re.S)
    attrs = dict(re.findall(r"([\w:-]+)\s*=\s*[\"']([^\"']*)[\"']", m.group(1)))
    inner = svg[m.end():svg.rindex("</svg>")]
    w = float(re.sub(r"[^\d.]", "", attrs["width"]))
    h = float(re.sub(r"[^\d.]", "", attrs["height"]))
    vb = attrs.get("viewBox") or "0 0 %g %g" % (w, h)
    return inner, w, h, vb, attrs.get("fill")


def scope(inner, p):
    """Prefixa ids, classes e keyframes do card com p (ex.: 'c1-')."""
    ids = set(re.findall(r"""\sid\s*=\s*["']([^"']+)["']""", inner))
    classes = set()
    for v in re.findall(r"""\sclass\s*=\s*["']([^"']+)["']""", inner):
        classes.update(v.split())
    kfs = set(re.findall(r"@keyframes\s+([\w-]+)", inner))

    for i in sorted(ids, key=len, reverse=True):
        inner = re.sub(r"""(\s(?:id|aria-labelledby)\s*=\s*["'])%s(["'])""" % re.escape(i),
                       lambda m, i=i: m.group(1) + p + i + m.group(2), inner)
        inner = re.sub(r"#" + re.escape(i) + r"(?![\w-])", "#" + p + i, inner)

    def fix_class_attr(m):
        return m.group(1) + " ".join(p + c for c in m.group(2).split()) + m.group(3)
    inner = re.sub(r"""(\sclass\s*=\s*["'])([^"']+)(["'])""", fix_class_attr, inner)

    def fix_style(m):
        css = m.group(2)
        for c in sorted(classes, key=len, reverse=True):
            css = re.sub(r"\." + re.escape(c) + r"(?![\w-])", "." + p + c, css)
        return m.group(1) + css + m.group(3)
    inner = re.sub(r"(<style[^>]*>)(.*?)(</style>)", fix_style, inner, flags=re.S)

    for k in sorted(kfs, key=len, reverse=True):
        inner = re.sub(r"(?<![\w-])" + re.escape(k) + r"(?![\w-])", p + k, inner)
    return inner


def build():
    cards = {}
    sizes = {}
    for name in ("stats", "langs", "streak"):
        cards[name] = split_card(get_card(name))
        k = STREAK_SCALE if name == "streak" else SCALE
        sizes[name] = (cards[name][1] * k, cards[name][2] * k)

    top = TITLE_H + 12
    row1_h = max(sizes["stats"][1], sizes["langs"][1])
    row1_w = sizes["stats"][0] + GAP + sizes["langs"][0]
    x0 = (W - row1_w) / 2
    row2_y = top + row1_h + 16
    H = int(round(row2_y + sizes["streak"][1] + PAD))

    layout = {
        "stats": ("c1-", x0, top + (row1_h - sizes["stats"][1]) / 2),
        "langs": ("c2-", x0 + sizes["stats"][0] + GAP, top + (row1_h - sizes["langs"][1]) / 2),
        "streak": ("c3-", (W - sizes["streak"][0]) / 2, row2_y),
    }
    parts = []
    for name, (p, x, y) in layout.items():
        inner, w, h, vb, fill = cards[name]
        fa = ' fill="%s"' % fill if fill else ""
        k = STREAK_SCALE if name == "streak" else SCALE
        parts.append(
            '<svg x="%.2f" y="%.2f" width="%.2f" height="%.2f" viewBox="%s"%s>%s</svg>'
            % (x, y, w * k, h * k, vb, fa, scope(inner, p))
        )

    mono = "'JetBrains Mono','Fira Code',Consolas,monospace"
    sans = "'Segoe UI',system-ui,-apple-system,sans-serif"
    TW = W / TITLE_SCALE
    line_w = int(TW - 44 - 356)
    title = (
        '<g transform="scale(%s)"><defs><linearGradient id="pt-l" x1="0" x2="1"><stop offset="0" stop-color="#2f81f7"/>'
        '<stop offset="1" stop-color="#2f81f7" stop-opacity="0"/></linearGradient></defs>'
        '<text x="28" y="49" font-family="%s" font-size="18" fill="#58a6ff">03</text>'
        '<text x="70" y="50" font-family="%s" font-size="28" font-weight="700" fill="#e6edf3">GitHub Stats</text>'
        '<text x="304" y="48" font-family="%s" font-size="15" letter-spacing="2" fill="#58a6ff" fill-opacity=".6">統計</text>'
        '<rect x="356" y="39" width="%d" height="1.5" fill="url(#pt-l)"/>'
        '<path d="M%d 40l4-4 4 4-4 4z" fill="#7dd3fc"/></g>'
        % (TITLE_SCALE, mono, sans, sans, line_w, int(TW - 32))
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="pt-t pt-d">'
        '<title id="pt-t">03 GitHub Stats</title>'
        '<desc id="pt-d">Painel de estatísticas do GitHub: stats, linguagens mais usadas e sequência de contribuições.</desc>'
        '<rect width="%d" height="%d" rx="10" fill="%s"/>%s%s</svg>\n'
        % (W, H, W, H, W, H, BG, title, "".join(parts))
    )
    ET.fromstring(svg)  # valida o XML antes de gravar
    return svg, H


def main():
    try:
        svg, H = build()
    except Exception as e:  # noqa: BLE001
        print("ERRO: %s (panel-stats.svg mantido)" % e, file=sys.stderr)
        return 1
    out = os.path.abspath(OUT)
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    os.replace(tmp, out)
    print("OK: %s (%dx%d, %d bytes)" % (out, W, H, len(svg.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
