FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc make libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY project/requirements.txt ./project/requirements.txt
RUN pip install --no-cache-dir -r project/requirements.txt

COPY project ./project

# Compile the C11 search engine ahead of time
RUN make -C project/c_engine clean all test

ENV UNISUP_HOST=0.0.0.0 \
    UNISUP_PORT=8000 \
    UNISUP_DB_PATH=/app/data/unisup.db

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["python3", "-m", "project.server"]
