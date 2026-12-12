FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt pytest
COPY . .
RUN python board/generate.py && python report/generate.py
EXPOSE 5000
CMD ["python", "app.py"]
