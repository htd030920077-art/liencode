FROM python:3.12-slim
WORKDIR /app
COPY app.py .
COPY web ./web
ENV LIENCODE_HOST=0.0.0.0 LIENCODE_DB=/data/projects.sqlite PYTHONUNBUFFERED=1
RUN mkdir /data && useradd -u 10001 -r liencode && chown liencode /data
USER liencode
EXPOSE 8080
CMD ["python","app.py"]
