# Optional local CPU demonstration. Mount trained checkpoints at /models.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VOICE_CHECKPOINT_DIR=/models
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY manage.py ./
COPY webapp ./webapp
COPY detector ./detector
COPY voice_detection ./voice_detection
EXPOSE 8000
# Django development server is appropriate only for the local course demo.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
