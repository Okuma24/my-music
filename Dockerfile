FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# FastAPIをポート5000で起動
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5000"]