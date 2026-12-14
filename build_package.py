"""Build a shareable local-install bundle from an explicit file allowlist."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent


def package_bytes():
    files = ["Allusion.html", "Start Allusion.cmd", "Start Allusion.command", "bootstrap.py", "server.py",
             "allusion.py", "access_control.py", "app_paths.py", "history_store.py", "historical_sources.py", "source_intake.py", "search_intent.py", "semantic_local.py", "serendipity_grounding.py", "serendipity_intersections.py", "passage_index.py", "serendipity_web.py", "serendipity.py", "SERENDIPITY.md", "PROJECTS.md", "research_trails.py", "research_folders.py", "concordance.py", "panther_memory.py", "CONCORDANCE.md", "assets/arbor-bestiary-notices.md", "assets/binding-artwork.md", "investigation.py", "adaptive_research.py", "research_retrieval.py", "source_quality.py", "scholarly_acquisition.py", "hypothesis.py", "nli_local.py", "evidence_decision.py", "ADAPTIVE_RESEARCH.md", "INVESTIGATION.md", "build_package.py", "requirements-core.txt",
             "SETUP.md", "PRIVACY.md", "web/admin.html", "public_fetch.py", "retire_legacy.py"]
    files += [str(path.relative_to(ROOT)) for path in sorted((ROOT / "config").glob("*.txt"))]
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name in files:
            info = ZipInfo.from_file(ROOT / name, "Allusion/" + name.replace("\\", "/"))
            # Preserve executable permission even when this ZIP is built on Windows.
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith(".command") else 0o100644) << 16
            info.compress_type = ZIP_DEFLATED
            data = (ROOT / name).read_bytes()
            if name.endswith(".command"):
                data = data.replace(b"\r\n", b"\n")
            archive.writestr(info, data)
    return output.getvalue()


if __name__ == "__main__":
    destination = ROOT / "dist" / "Allusion-Windows-Mac.zip"
    destination.parent.mkdir(exist_ok=True)
    destination.write_bytes(package_bytes())
    # Keep previously shared download filenames working with the same bundle.
    (destination.parent / "Allusion-Windows.zip").write_bytes(destination.read_bytes())
    print(destination)
