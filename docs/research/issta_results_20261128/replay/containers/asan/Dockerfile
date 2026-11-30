ARG BASE=cle-four-bank-go:20261124
FROM ${BASE}
ARG LLVM_VERSION=1:19.1.7-3~deb12u1
RUN set -eu; \
    libc_before="$(dpkg-query -W -f='${Version}' libc6)"; \
    apt-get update; \
    apt-get install -y --no-install-recommends --no-upgrade "clang-19=${LLVM_VERSION}"; \
    temp="$(mktemp -d)"; \
    cd "$temp"; \
    apt-get download "libclang-rt-19-dev=${LLVM_VERSION}"; \
    dpkg-deb -x libclang-rt-19-dev_*.deb "$temp/extract"; \
    resource="$(clang-19 -print-resource-dir)/lib/linux"; \
    mkdir -p "$resource"; \
    cp "$temp"/extract/usr/lib/llvm-19/lib/clang/19/lib/linux/libclang_rt.asan*x86_64* "$resource/"; \
    clang-19 --version; \
    test "$(dpkg-query -W -f='${Version}' libc6)" = "$libc_before"; \
    cd /; \
    rm -rf "$temp" /var/lib/apt/lists/*
