FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p data /spool /inbox && chown -R 10001:10001 data /spool /inbox
USER 10001:10001
CMD ["gunicorn","--bind=0.0.0.0:8000","--workers=2","--no-control-socket","oic.wsgi:application"]
