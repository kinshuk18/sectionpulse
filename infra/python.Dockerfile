# Model service and the one-shot database loader
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY infra/python-requirements.txt .
RUN pip install --no-cache-dir -r python-requirements.txt
COPY etl/__init__.py etl/session.py etl/
COPY ml/ ml/
COPY db/ db/
COPY reports/ reports/
RUN useradd --uid 10001 app && chown -R app db reports
USER app
