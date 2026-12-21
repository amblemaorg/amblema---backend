FROM python:3.12-slim

WORKDIR /home

# Vademécum (INF-01): Ghostscript comprime las fichas PDF.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ghostscript \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

ENTRYPOINT ["python"]

CMD ["run.py"]
