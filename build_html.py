"""Embed the artwork into a portable, dependency-free HTML application."""
import base64
import html as html_utils
import os
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> Path:
    template = (ROOT / "web" / "Allusion.template.html").read_text(encoding="utf-8")
    html = template
    font = (ROOT / "assets/fonts/UnifrakturCook-Bold.ttf").read_bytes()
    license_text = (ROOT / "assets/fonts/UnifrakturCook-OFL.txt").read_text(encoding="utf-8")
    for key, value in {
        "MANUSCRIPT_STYLES": (ROOT / "web/manuscript.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/yale.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/serendipity.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/folders.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/workspace.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/investigation.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/living-manuscript.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/atmosphere.css").read_text(encoding="utf-8"),
        "BINDING_STYLES": "\n".join((ROOT / "web" / name).read_text(encoding="utf-8") for name in ("binding.css", "citation-root.css", "third-face.css", "awaken.css")),
        "ATMOSPHERE_SCRIPT": "\n".join((ROOT / "web" / name).read_text(encoding="utf-8") for name in ("project-tree.js", "citation-root.js", "binding.js", "atmosphere.js", "third-face.js", "awaken.js")),
        "INTENT_STYLES": (ROOT / "web/intent.css").read_text(encoding="utf-8"),
        "BESTIARY_SCRIPT": (ROOT / "web/bestiary.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/arbor-beasts.js").read_text(encoding="utf-8"),
        **{name.upper()+"_RIG": (ROOT / ("web/"+name+".svg")).read_text(encoding="utf-8") for name in ("amphisbaena", "parandrus", "basilisk", "panther", "manticore", "hydra")},
        "YALE_RIG": (ROOT / "web/yale.svg").read_text(encoding="utf-8"),
        "FOLDERS_SCRIPT": (ROOT / "web/folders.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/workspace.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/investigation.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/adaptive.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/hypothesis.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/concordance.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/associations.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/hunt.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/living-manuscript.js").read_text(encoding="utf-8"),
        "ATLAS_SCRIPT": (ROOT / "web/atlas.js").read_text(encoding="utf-8"),
        "INTENT_SCRIPT": (ROOT / "web/intent.js").read_text(encoding="utf-8"),
        "MANUSCRIPT_FONT": "data:font/ttf;base64," + base64.b64encode(font).decode("ascii"),
        "FONT_LICENSE": html_utils.escape(license_text),
    }.items():
        if html.count("{{" + key + "}}") != 1:
            raise ValueError(f"Expected exactly one {key} slot")
        html = html.replace("{{" + key + "}}", value)
    for key, name in {"AMPHISBAENA_IMAGE": "allusion-amphisbaena.png", "PARANDRUS_IMAGE": "allusion-parandrus.png", "BASILISK_IMAGE": "allusion-basilisk.png", "BEAST_IMAGE": "allusion-medieval-tree.png", "HERO_IMAGE": "allusion-yale.png",
                      "ROCHESTER_IMAGE": "W.18.146R.jpg",
                      "MANTICORE_IMAGE": "allusion-manticore.png", "HYDRA_IMAGE": "allusion-hydra.png",
                      "PANTHER_IMAGE": "allusion-panther.png", "PHOENIX_IMAGE": "allusion-phoenix.png", "MANDRAKE_IMAGE": "allusion-marginal-hound.png",
                      **{"BINDING_"+name.upper(): "binding-"+name+".png" for name in ("coil", "porters", "reader")},
                      "RESEARCH_TREE_IMAGE": "allusion-research-tree-bare.png", "RESEARCH_LEAF_IMAGE": "allusion-research-leaf.png"}.items():
        if html.count("{{" + key + "}}") != 1:
            raise ValueError(f"Expected exactly one {key} image slot")
        image = (ROOT / "assets" / name).read_bytes()
        mime = "image/jpeg" if name.endswith(".jpg") else "image/png"
        html = html.replace("{{" + key + "}}", "data:" + mime + ";base64," + base64.b64encode(image).decode("ascii"))
    output = ROOT / "Allusion.html"
    # Do not expose a truncated application to a running server or sync client.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, suffix=".html.tmp", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(html)
    try:
        for attempt in range(4):
            try:
                os.replace(temporary, output)
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(.15)
    finally:
        temporary.unlink(missing_ok=True)
    return output


if __name__ == "__main__":
    print(build())
