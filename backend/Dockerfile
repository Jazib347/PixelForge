FROM python:3.12-slim AS core-build
RUN apt-get update && apt-get install -y --no-install-recommends g++ make nlohmann-json3-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY os-core ./os-core
RUN make -C os-core

FROM python:3.12-slim AS runtime
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements-persistence.txt /tmp/requirements-persistence.txt
COPY backend/requirements-core.txt /tmp/requirements-core.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements-persistence.txt \
    -r /tmp/requirements-core.txt
COPY backend ./backend
COPY database ./database
COPY frontend ./frontend
COPY --from=core-build /src/os-core/pixelforge ./os-core/pixelforge

FROM runtime AS test
RUN python -m pip install --no-cache-dir pytest httpx
