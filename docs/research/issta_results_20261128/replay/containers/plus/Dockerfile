FROM cle-four-bank-go:20261124
ARG TOOL
RUN apt-get update && apt-get install -y --no-install-recommends "$TOOL" && rm -rf /var/lib/apt/lists/*
