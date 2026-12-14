"""Package cloud deployment files without local data, credentials, or git history."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
FILES = ["Dockerfile", ".dockerignore", "compose.yaml", "requirements-core.txt",
         "allusion.py", "server.py", "access_control.py", "app_paths.py",
         "history_store.py", "historical_sources.py", "source_intake.py", "search_intent.py", "semantic_local.py", "serendipity_grounding.py", "serendipity_intersections.py", "passage_index.py", "serendipity_web.py", "serendipity.py", "SERENDIPITY.md", "PROJECTS.md", "research_trails.py", "research_folders.py", "concordance.py", "panther_memory.py", "CONCORDANCE.md", "assets/arbor-bestiary-notices.md", "assets/binding-artwork.md", "investigation.py", "adaptive_research.py", "research_retrieval.py", "source_quality.py", "scholarly_acquisition.py", "hypothesis.py", "nli_local.py", "evidence_decision.py", "ADAPTIVE_RESEARCH.md", "INVESTIGATION.md", "public_fetch.py", "Allusion.html",
         "web/admin.html", "deploy/Caddyfile", "deploy/cloud.env.example", "CLOUD_SETUP.md", "retire_legacy.py"]


def build():
    target = ROOT / "dist" / "Allusion-Cloud.zip"
    target.parent.mkdir(exist_ok=True)
    files = FILES + [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "config").glob("*.txt"))]
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(ROOT / name, "Allusion/" + name)
    return target


if __name__ == "__main__":
    print(build())
