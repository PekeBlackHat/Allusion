"""Embed the artwork into a portable, dependency-free HTML application."""
import base64
import html as html_utils
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build() -> Path:
    template = (ROOT / "web" / "Allusion.template.html").read_text(encoding="utf-8")
    html = template
    font = (ROOT / "assets/fonts/UnifrakturCook-Bold.ttf").read_bytes()
    license_text = (ROOT / "assets/fonts/UnifrakturCook-OFL.txt").read_text(encoding="utf-8")
    for key, value in {
        "MANUSCRIPT_STYLES": (ROOT / "web/manuscript.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/yale.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/serendipity.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/folders.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/workspace.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/investigation.css").read_text(encoding="utf-8"),
        "NEWS_STYLES": (ROOT / "web/news.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/evidence.css").read_text(encoding="utf-8") + "\n" + (ROOT / "web/griffin.css").read_text(encoding="utf-8"),
        "BESTIARY_SCRIPT": (ROOT / "web/bestiary.js").read_text(encoding="utf-8"),
        "GRIFFIN_RIG": (ROOT / "web/griffin.svg").read_text(encoding="utf-8"),
        "YALE_RIG": (ROOT / "web/yale.svg").read_text(encoding="utf-8"),
        "FOLDERS_SCRIPT": (ROOT / "web/folders.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/workspace.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/investigation.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/adaptive.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/hypothesis.js").read_text(encoding="utf-8"),
        "ATLAS_SCRIPT": (ROOT / "web/atlas.js").read_text(encoding="utf-8"),
        "NEWS_SCRIPT": (ROOT / "web/evidence.js").read_text(encoding="utf-8") + "\n" + (ROOT / "web/news.js").read_text(encoding="utf-8"),
        "MANUSCRIPT_FONT": "data:font/ttf;base64," + base64.b64encode(font).decode("ascii"),
        "FONT_LICENSE": html_utils.escape(license_text),
    }.items():
        if html.count("{{" + key + "}}") != 1:
            raise ValueError(f"Expected exactly one {key} slot")
        html = html.replace("{{" + key + "}}", value)
    for key, name in {"BEAST_IMAGE": "allusion-medieval-tree.png", "HERO_IMAGE": "allusion-yale.png", "GRIFFIN_IMAGE": "allusion-dispatch-griffin.png",
                      "PANTHER_IMAGE": "allusion-panther.png", "PHOENIX_IMAGE": "allusion-phoenix.png", "MANDRAKE_IMAGE": "allusion-mandrake.png", "HOUND_IMAGE": "allusion-marginal-hound.png",
                      "RESEARCH_TREE_IMAGE": "allusion-research-tree-bare.png", "RESEARCH_LEAF_IMAGE": "allusion-research-leaf.png"}.items():
        if html.count("{{" + key + "}}") != 1:
            raise ValueError(f"Expected exactly one {key} image slot")
        image = (ROOT / "assets" / name).read_bytes()
        html = html.replace("{{" + key + "}}", "data:image/png;base64," + base64.b64encode(image).decode("ascii"))
    output = ROOT / "Allusion.html"
    output.write_text(html, encoding="utf-8")
    return output


if __name__ == "__main__":
    print(build())
