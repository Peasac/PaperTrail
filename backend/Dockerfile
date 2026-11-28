FROM python:3.11-slim
# tesseract for the OCR fallback (eng + hin); libgl/libglib for OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
      tesseract-ocr tesseract-ocr-hin libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/pyproject.toml .
COPY backend/app ./app
COPY backend/alembic.ini .
ARG EXTRAS=forensics,watch
RUN pip install --no-cache-dir -e ".[${EXTRAS}]"
COPY data /app/data
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
