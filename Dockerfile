FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV MODEL_DIR=/srv/models PYTHONUNBUFFERED=1
COPY helpdesk helpdesk
# Models are baked in, so the first question does not wait for a download.
RUN python -m helpdesk.download_models
COPY policies policies
RUN useradd --no-create-home app && chown -R app /srv/models
USER app
CMD ["uvicorn", "helpdesk.api:app", "--host", "0.0.0.0", "--port", "8000"]
