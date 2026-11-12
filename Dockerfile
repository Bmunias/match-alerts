FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml .
COPY src/ src/
COPY config/ config/
RUN pip install --no-cache-dir --no-deps .

RUN useradd --create-home appuser
USER appuser

# Default: run the polling pipeline. docker-compose overrides this for the API service.
CMD ["python", "-m", "match_alerts"]
