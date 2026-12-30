# Serving image — pure numpy engine, NO torch. All heavy ML is precomputed
# offline (scripts/build_catalog.py) and the artifacts are baked in via data/.
FROM python:3.11-slim

WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY data/ ./data/

ENV DATA_DIR=/app/data
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
