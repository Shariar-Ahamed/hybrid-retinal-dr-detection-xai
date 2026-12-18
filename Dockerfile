# Hugging Face Spaces Docker Configuration (PredictRX Retina FastAPI + PostgreSQL Backend)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    DEVICE=cpu \
    PORT=7860

# Minimal system runtime libraries for OpenCV headless, PyMuPDF, and psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user required by Hugging Face Docker Spaces (UID 1000)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH="/home/user/.local/bin:$PATH"

WORKDIR $HOME/app

COPY --chown=user:user backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r backend/requirements.txt

# Copy core ML modules, trained checkpoints, and modular FastAPI backend
COPY --chown=user:user src/ ./src/
COPY --chown=user:user models/ ./models/
COPY --chown=user:user backend/ ./backend/

# Ensure private retinal scan storage directory exists outside public web roots
RUN mkdir -p /home/user/app/backend/storage/private

EXPOSE 7860

# Run Alembic migrations safely when DATABASE_URL is provided, then start Uvicorn
CMD ["sh", "-c", "if [ -n \"$DATABASE_URL\" ]; then python -m alembic -c backend/alembic.ini upgrade head; fi && exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
