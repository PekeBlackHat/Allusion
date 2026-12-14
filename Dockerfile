FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ALLUSION_DATA_DIR=/data
WORKDIR /app
COPY requirements-core.txt ./
RUN pip install --no-cache-dir -r requirements-core.txt \
    && useradd --uid 10001 --create-home allusion \
    && mkdir /data && chown allusion:allusion /data
COPY allusion.py server.py access_control.py app_paths.py history_store.py historical_sources.py source_intake.py research_trails.py research_folders.py concordance.py panther_memory.py investigation.py adaptive_research.py research_retrieval.py source_quality.py scholarly_acquisition.py hypothesis.py nli_local.py evidence_decision.py search_intent.py semantic_local.py serendipity_grounding.py serendipity_intersections.py passage_index.py serendipity_web.py serendipity.py public_fetch.py retire_legacy.py ./
COPY config/ ./config/
COPY Allusion.html ./
COPY web/admin.html ./web/admin.html
USER allusion
EXPOSE 8765
CMD ["python", "server.py", "--shared", "--host", "0.0.0.0"]
