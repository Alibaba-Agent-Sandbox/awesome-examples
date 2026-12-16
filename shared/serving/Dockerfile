FROM python:3.10-slim-bookworm
WORKDIR /opt/agents-api
COPY shared/serving/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY shared/serving/*.py ./
COPY shared/serving/ui ./ui
USER 65532:65532
EXPOSE 8080
CMD ["python", "/opt/agents-api/serve.py", "--host", "0.0.0.0", "--port", "8080"]
