"""Render the offline design guide using Pandoc and optionally Graphviz."""

import argparse
from pathlib import Path
import re, json, subprocess, textwrap
from xml.etree import ElementTree as ET


def q(s):
    return json.dumps(s, ensure_ascii=False)


if not Path("docs/ITP-design.md").is_file():
    raise SystemExit("Run this command in the project root.")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--diagrams", action="store_true", help="Update SVG diagrams with Graphviz"
)
args = parser.parse_args()
captions = [
    "Invoice delivery and review",
    "Three independent checks",
    "First invoice and independent callback",
    "Decentralized architecture",
]


def draw(idx, code, file):
    lines = [
        "digraph G {",
        'graph [charset="UTF-8",bgcolor="#FAFBFC",pad=0.25,nodesep=0.24,ranksep=0.48,fontname="DejaVu Sans",fontsize=13,fontcolor="#155A56",splines=polyline];',
        'node [shape=box,style="filled,rounded",fontname="DejaVu Sans",fontsize=12,margin="0.15,0.10",color="#C7D6E4",fillcolor="#FFFFFF",fontcolor="#132E48",penwidth=1.1];',
        'edge [fontname="DejaVu Sans",fontsize=10,color="#637D91",fontcolor="#243F58",penwidth=1.2,arrowsize=0.66];',
    ]
    nodes = set()

    def node(a):
        n = re.fullmatch(r'([A-Z][0-9]?)(?:([\[{])"([^"]+)"[\]}])?', a.strip())
        assert n, a
        key = n[1]
        if n[3]:
            nodes.add(key)
            width = 18 if idx == 2 else 23
            lab = "\n".join(
                textwrap.wrap(
                    n[3], width=width, break_long_words=False, break_on_hyphens=False
                )
            )
            opt = ""
            if n[2] == "{":
                opt = ',fillcolor="#DEEEFB",color="#8EACC6",shape=hexagon'
            if key in (("A", "H"), ("A", "K"), ("A", "J"), ("A2", "B1"))[idx - 1]:
                opt = ',fillcolor="#0C5B56",color="#0C5B56",fontcolor="#FFFFFF"'
            if key in (("M",), ("N",), ("G",), ())[idx - 1]:
                opt = ',fillcolor="#FFE1E0",color="#EEB0B5",fontcolor="#8D2737"'
            if key in (("K",), ("L",), ("L",), ())[idx - 1]:
                opt = ',fillcolor="#D4F1E5",color="#A0D4C0",fontcolor="#154C3E"'
            if key in (("L",), ("M",), ("C", "E", "H", "K"), ())[idx - 1]:
                opt = ',fillcolor="#FFF1DA",color="#EDD0A3",fontcolor="#7A4A14"'
            lines.append(f"{key} [label={q(lab)}{opt}];")
        else:
            assert key in nodes
        return key

    for line in code.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        if line.startswith("subgraph"):
            a, b = re.fullmatch(r'subgraph (\w+)\["(.+)"\]', line).groups()
            lines.append(
                "subgraph cluster_"
                + a
                + " {label="
                + q(b)
                + ';margin=17;style="rounded,filled";color="#C9DFDD";fillcolor="#E8F4F2";'
            )
        elif line == "end":
            lines.append("}")
        elif "-->" in line:
            a, b = line.split("-->")
            label = ""
            if b.startswith("|"):
                _, label, b = b.split("|", 2)
                label = label.strip('"')
            ka = node(a)
            kb = node(b)
            lines.append(f"{ka} -> {kb} [label={q(label)}];")
        else:
            node(line)
    lines.append("}")
    raw = "\n".join(lines).encode()
    file.write_bytes(subprocess.check_output(["dot", "-Tsvg"], input=raw))
    assert len(
        ET.parse(file).findall('.//{http://www.w3.org/2000/svg}g[@class="node"]')
    ) == len(nodes)


figures = []
for idx, desc in enumerate(captions, 1):
    file = Path(f"docs/diagrams/{idx:02}.svg")
    if args.diagrams:
        draw(idx, file.with_suffix(".mmd").read_text(encoding="utf-8"), file)
    if not file.is_file():
        raise SystemExit(f"{file} missing. Rebuild with --diagrams.")
    src = f"diagrams/{file.name}"
    figures.append(
        f'<figure><a href="{src}"><img src="{src}" alt="{desc}"></a>'
        f"<figcaption>{desc} · Select to enlarge</figcaption></figure>"
    )

content = subprocess.check_output(
    [
        "pandoc",
        "-f",
        "gfm",
        "-t",
        "html5",
        "--wrap=none",
        "--no-highlight",
        "docs/ITP-design.md",
    ],
    text=True,
)
content = content.replace(' id="', ' id="design-')
links = [
    f'<a href="#{key}">{t}</a>'
    for key, t in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', content)
]
content = content.replace("<table", '<div class="scroll"><table').replace(
    "</table>", "</table></div>"
)
content = content.replace(
    "</h1>",
    '</h1><details><summary>Show chapters</summary><div class="chapters">'
    + "".join(links)
    + "</div></details>",
)
result = [
    f'<section id="design">{content}<p class="end"><a href="#start">Back to top ↑</a></p></section>',
    '<section id="diagrams"><h2>Architecture and workflows</h2>'
    + "".join(figures)
    + '<p class="end"><a href="#start">Back to top ↑</a></p></section>',
]
Path("docs/index.html").write_text(
    """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'">
<title>Invoice review · ITP-MVP</title>
<style>
*{box-sizing:border-box} html{scroll-padding-top:2rem} body{margin:0 auto;background:#fcfcfa;color:#1a3045;font:1rem/1.62 system-ui,sans-serif}
main,header{width:min(94%,56rem);margin-inline:auto}header{padding:3rem 0 1.7rem}
small,figcaption,.end{font-size:.84rem;color:#476174}
header small{font-weight:680;letter-spacing:.11em;text-transform:uppercase}
header strong{display:block;font:600 clamp(2.15rem,6vw,3.8rem)/1.07 Georgia,serif;letter-spacing:-.04em;margin:.9rem 0}
a{color:#00655f;text-underline-offset:3px}
nav,.chapters{display:flex;flex-wrap:wrap;gap:.45rem 1rem;margin-top:1.35rem}
nav a{font-size:.9rem;font-weight:600}.chapters{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,21rem),1fr))}
section{border-top:3px solid #04625b;padding:1.5rem 0}
h1,h2,h3{line-height:1.22;letter-spacing:-.024em;text-wrap:balance}
h1{font-size:clamp(1.7rem,4vw,2.4rem);margin:.4rem 0 .8rem}
h2{font-size:1.55rem;margin:2.4rem 0 .85rem}h3{font-size:1.18rem;margin:1.75rem 0 .7rem}
p,li{max-width:76ch}p,td,th,li{overflow-wrap:anywhere;hyphens:auto}
details{padding:.75rem 1rem;background:#edf3f4;font-size:.92rem;margin:1.3rem 0}
summary{font-weight:600;cursor:pointer}blockquote{margin:1rem 0;padding:.3rem 1.2rem;background:#e8f4f0;border-left:3px solid #248478}
code{font-size:.91em;background:#edf3f4;border-radius:.2em;padding:0 .2em}
pre{overflow:auto;background:#182e43;color:#e3f7f0;padding:1.1rem;border-radius:.45rem;line-height:1.5}
pre code{background:transparent;padding:0}.scroll{overflow-x:auto;margin:1.4rem 0;}
table{border-collapse:collapse;font-size:.94rem;width:100%;min-width:33rem}
td,th{padding:.63rem .72rem;vertical-align:top;text-align:left;border-bottom:1px solid #d5dee0}
th{background:#e2eeed;color:#153f42}tr:nth-child(even){background:#f1f5f6}
figure{margin:1.5rem 0;text-align:center}img{margin:auto;max-width:100%;height:auto}hr{border:none;border-top:1px solid #c5d3d5}
@media print{body{font-size:10pt}nav,details,.end{display:none}section{break-before:page}tr,figure,pre,blockquote{break-inside:avoid}h2,h3{break-after:avoid}.scroll{overflow:visible}table{min-width:0}pre{white-space:pre-wrap}}
</style>
</head>
<body>
<header id="start">
<small>ITP-MVP · Technical design · Observation mode</small>
<strong>Invoice review</strong>
<p>Compare incoming invoices with approved orders, suppliers and payment accounts.</p>
<nav aria-label="Contents"><a href="#design">Technical design</a><a href="#diagrams">Architecture and workflows</a><a href="../demo/invoice-checks.html">Explore scenarios →</a></nav>
<p><small>Offline guide. The <code>referenz-0.1</code> tag preserves the original reference files. See the <a href="../README.md">README</a>.</small></p>
</header>
<main>"""
    + "".join(result)
    + """</main>
</body></html>"""
)
