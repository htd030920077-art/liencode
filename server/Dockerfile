FROM python:3.12-slim
RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<4" "cryptography>=44,<51"
WORKDIR /app
COPY app.py team.py vault.py ./
COPY web ./web
ENV LIENCODE_HOST=0.0.0.0 LIENCODE_DB=/data/projects.sqlite PYTHONUNBUFFERED=1
RUN mkdir /data && useradd -u 10001 -r liencode && chown liencode /data
USER liencode
EXPOSE 8080
CMD ["python","app.py"]
