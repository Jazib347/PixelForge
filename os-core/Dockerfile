FROM ubuntu:24.04 AS toolchain
RUN apt-get update && apt-get install -y --no-install-recommends g++ make nlohmann-json3-dev python3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /core
COPY . .

FROM toolchain AS isolated
RUN make test && make test-asan
CMD ["make", "test"]

FROM toolchain AS production
RUN apt-get update && apt-get install -y --no-install-recommends python3-pil \
    && rm -rf /var/lib/apt/lists/*
RUN make && make test-integration
ENTRYPOINT ["/core/pixelforge"]
