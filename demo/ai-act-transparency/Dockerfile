# Copyright 2026 ACTI-X Project
# SPDX-License-Identifier: Apache-2.0
#
# The ACTI-X AI Act demo (README): sends Open Compliance Lineage spans to Permguard Admin and serves
# the profile's catalog and the evidence they name. Built from the repository's root, since the
# catalog is the profile's: docker build -f demo/ai-act-transparency/Dockerfile .

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY demo/ai-act-transparency/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY profiles/ai-act/catalog.json /app/profiles/ai-act/catalog.json
COPY demo/ai-act-transparency/app.py /app/demo/ai-act-transparency/app.py
USER 65532:65532
# The catalog and the evidence are served here.
EXPOSE 14390
ENTRYPOINT ["python", "-I", "/app/demo/ai-act-transparency/app.py"]
