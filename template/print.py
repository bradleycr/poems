"""Make a print-ready PDF from a reader page: one leaf per page, at trim size.

The reader stacks its leaves absolutely, one visible at a time, so its own CSS
cannot be printed. This lifts the <style> block and the leaf markup out of the
built page, lays the leaves out as a plain sequence of pages, and hands the
result to headless Chrome.
"""
import os, re, subprocess, sys, pathlib

TRIM = {"vol-1": (140, 216), "vol-2": (140, 216)}
CHROME = os.environ.get("CHROME_BIN") or \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def build(vol: str) -> pathlib.Path:
    src = pathlib.Path(f"docs/{vol}/index.html")
    html = src.read_text(encoding="utf-8")

    styles = "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))
    leaves = re.findall(r'<section class="leaf[^"]*".*?</section>', html, re.S)
    if not leaves:
        sys.exit(f"{vol}: no leaves found")

    w, h = TRIM.get(vol, (140, 216))
    css = f"""
@page{{size:{w}mm {h}mm;margin:0}}
html,body{{margin:0;padding:0;height:auto;background:#fff;overflow:visible}}
#stage,#bar,#nav,#tools{{display:none!important}}
#book{{display:block;position:static;height:auto;width:auto;aspect-ratio:auto;
 perspective:none;transform:none!important;box-shadow:none;--cols:1}}
.leaf{{display:block!important;position:relative!important;left:auto!important;
 top:auto!important;width:{w}mm;height:{h}mm;margin:0;transform:none!important;
 animation:none!important;box-shadow:none!important;break-after:page;
 page-break-after:always;overflow:hidden}}
.leaf:last-of-type{{break-after:auto;page-break-after:auto}}
.leaf .edit{{display:none!important}}
"""
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{vol} print</title><style>{styles}</style><style>{css}</style>
</head><body class="print">{''.join(leaves)}</body></html>"""
    out_html = pathlib.Path(f"build/{vol}-print.html")
    out_html.parent.mkdir(exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")

    pdf = pathlib.Path(f"docs/{vol}.pdf")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                    "--disable-dev-shm-usage", "--hide-scrollbars",
                    "--no-pdf-header-footer", "--virtual-time-budget=8000",
                    f"--print-to-pdf={pdf.resolve()}", out_html.resolve().as_uri()],
                   check=True, capture_output=True)
    print(f"{vol}: {len(leaves)} leaves -> {pdf} ({pdf.stat().st_size//1024} KB)")
    return pdf


if __name__ == "__main__":
    vols = sys.argv[1:] or ["vol-1", "vol-2"]
    for v in vols:
        build(v)
