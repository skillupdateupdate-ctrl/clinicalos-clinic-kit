import json, re
from pathlib import Path
from html import escape as h

BASE = "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/micro-tool-empire"
LANG = dict(en="English", te="తెలుగు", hi="हिन्दी", id="Indonesia", es="Español")
ROOT = Path(__file__).parent


def read(name):
    return (ROOT / name).read_text(encoding="utf8")


LABELS = dict(
    zip(
        LANG,
        zip(
            *(line.split("|") for line in read("labels.txt").splitlines()), strict=True
        ),
    )
)
adult = [(26, 45, 18, 110, 1), (27, 70, 20, 400), 28]
TOOLS = {
    "abg": (
        12,
        [
            ("pH", 7.29, 6, 8.5),
            ("PaCO₂ (mmHg)", 30, 1, 250),
            ("HCO₃⁻ (mmol/L)", 14, 1, 100),
        ],
    ),
    "egfr": (24, adult + [(31, 1, 0.05, 50)]),
    "bmi": (32, adult + [(34, 170, 90, 250), (35, 1.2, 1, 2.5)]),
    "payout": (
        37,
        [(39, 1000, 0), (40, 85, 0.001), (41, 10, 0, 100), (42, 2, 0, 100), (43, 0, 0)],
    ),
    "emi": (
        45,
        [
            (47, 100000, 0),
            (48, 9, 0, 100),
            (49, 60, 1, 600, 1),
            (50, 5000, 0),
            (51, 10, 0, 100),
        ],
    ),
    "gst": (53, [(55, 700, 0), (56, 1000, 0.01), ("GST %", 18, 0, 100)]),
    "json": (60, [("JSON", "textarea", '{"valid":true}')]),
    "counter": (62, [(64, "textarea", "")]),
    "meta": (68, [(70, "text", ""), (71, "text", ""), ("URL", "url", "")]),
    "entropy": (72, [(74, "password", ""), (75, 32, 16, 256, 1)]),
}


def category(k):
    return 9 if k < 37 else 10 if k < 60 else 11


def field(spec, t):
    if spec == 28:
        return f'<label>{h(t[28])}<select><option value="F">{h(t[29])}</option><option value="M">{h(t[30])}</option></select></label>'
    label, value, *opts = spec
    if isinstance(value, str):
        req = "" if label in (64, 74) else "required"
        common = f'{req} maxlength="100000" autocomplete="off" spellcheck="false"'
        control = (
            f"<textarea {common}>{h(opts[0])}</textarea>"
            if value == "textarea"
            else f'<input type="{h(value)}" {common}>'
        )
    else:
        lo, *rest = opts
        hi = rest[0] if rest else 1e12
        step = rest[1] if len(rest) > 1 else "any"
        control = f'<input required type="number" min="{lo}" max="{hi}" step="{step}" value="{value}">'
    return f"<label>{h(t[label] if isinstance(label,int) else label)}{control}</label>"


def encoded(obj):
    return (
        json.dumps(obj, ensure_ascii=False)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )


def generate_static_tool_site(
    output_dir="docs", base_url=BASE, languages=tuple(LANG), tools=tuple(TOOLS)
):
    base = base_url.rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9_-]+)*", base):
        raise ValueError("Use an HTTPS site root without query parameters.")
    if (
        not languages
        or not tools
        or set(languages) - LANG.keys()
        or set(tools) - TOOLS.keys()
    ):
        raise ValueError("Select valid tools and languages.")
    root = Path(output_dir)
    (root / "tools").mkdir(parents=True, exist_ok=True)
    urls = []

    def path(slug, l):
        return (
            ("tools/" + slug if slug else "index")
            + ("" if l == "en" else "-" + l)
            + ".html"
        )

    for lang in languages:
        t = LABELS[lang]
        for slug in ["", *tools]:
            filename = path(slug, lang)
            url = base + "/" + filename
            urls.append(url)
            prefix = "../" if slug else ""
            alt = nav = ""
            for l in languages:
                target = path(slug, l)
                alt += f'<link rel="alternate" hreflang="{h(l)}" href="{h(base+"/"+target)}">'
                nav += f'<a lang="{h(l)}" href="{h(prefix+target)}">{h(LANG[l])}</a>'
            extra = script = ""
            if slug:
                k, specs = TOOLS[slug]
                title, desc = t[k : k + 2]
                faq = [(t[5], desc), (t[6], t[7])]
                schema = {
                    "@context": "https://schema.org",
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a},
                        }
                        for q, a in faq
                    ],
                }
                extra = f'<script type="application/ld+json">{encoded(schema)}</script>'
                body = f"<p>{h(desc)}</p>"
                if category(k) == 9:
                    body += f"<strong>{h(t[8])}</strong>"
                body += (
                    f'<form id="{h(slug)}">'
                    + "".join(field(s, t) for s in specs)
                    + f'<div class="row"><button>{h(t[1])}</button><button type="reset">{h(t[2])}</button></div></form><aside><div class="row"><b>{h(t[3])}</b><button id="copy">{h(t[76])}</button></div><pre aria-live="polite"></pre></aside>'
                )
                body += "".join(
                    f"<details><summary>{h(q)}</summary>{h(a)}</details>"
                    for q, a in faq
                )
                script = (
                    "<script>const t="
                    + encoded(t)
                    + ";\n"
                    + read("calculators.js")
                    + "</script>"
                )
            else:
                title = t[0]
                desc = " · ".join([*t[9:12], t[7]])
                body = f"<p>{h(t[7])}</p><section>"
                for i, key in enumerate(tools, 1):
                    k = TOOLS[key][0]
                    body += f'<article><small>{i:02} / {h(t[category(k)])}</small><a href="{h(path(key,lang))}">{h(t[k])} ↗</a><p>{h(t[k+1])}</p></article>'
                body += "</section>"
            page = f"""<!doctype html><html lang="{h(lang)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{h(title)} · Micro Tools</title><meta name="description" content="{h(desc)}"><link rel="canonical" href="{h(url)}">{alt}{extra}<style>{read("style.css")}</style></head><body><main><header><a href="{h(prefix+path("",lang))}">◈ MICRO TOOLS</a><nav>{nav}</nav></header><h1>{h(title)}</h1>{body}</main>{script}</body></html>"""
            (root / filename).write_text(page, encoding="utf8")
    (root / "sitemap.xml").write_text(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{h(u)}</loc></url>" for u in urls)
        + "</urlset>",
        encoding="utf8",
    )
    (root / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n"
    )
    if "en" not in languages:
        (root / "index.html").write_bytes((root / path("", languages[0])).read_bytes())
    return urls


def opportunity(volume, difficulty, cpc, country):
    import math

    if not country.strip() or volume < 0 or not 0 <= difficulty <= 100:
        raise ValueError("Check market and keyword inputs")
    return round(
        min(1, math.log10(volume + 1) / 5)
        * (100 - difficulty)
        * {"Low": 0.6, "Medium": 0.8, "High": 1}[cpc],
        2,
    )


def audit(rows):
    issues = []
    for field in ("domain", "repo"):
        values = [r[field].strip().lower().rstrip("/") for r in rows]
        if field == "domain":
            values = [
                re.sub(r"^(?:https?://)?(?:www\.)?", "", v).split("/")[0].rstrip(".")
                for v in values
            ]
        else:
            values = [
                v.removeprefix("https://github.com/").removesuffix(".git")
                for v in values
            ]
        if len(set(values)) != len(rows) or "" in values:
            issues.append("Missing or reused " + field)
    for row in rows:
        if row["crosslink"] or row["redirect"]:
            issues.append("Blocked link or 301 on " + row["domain"])
    return issues


if __name__ == "__main__":
    generate_static_tool_site()
