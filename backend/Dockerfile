FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchaudio==2.8.0
RUN pip install --no-cache-dir -r requirements.txt "whisperx==3.7.4" "transformers>=4.48,<5" "imageio-ffmpeg==0.6.0"
COPY backend/app ./app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8030"]
