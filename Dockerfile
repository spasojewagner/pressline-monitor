FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.lock pyproject.toml ./
RUN pip install -r requirements.lock
COPY src ./src
COPY config ./config
COPY alembic ./alembic
COPY alembic.ini ./
RUN pip install --no-deps . && useradd --create-home pressline && mkdir /data /lake && chown -R pressline /data /lake /app
USER pressline
ENV DATA_DIR=/data LAKE_DIR=/lake
EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
