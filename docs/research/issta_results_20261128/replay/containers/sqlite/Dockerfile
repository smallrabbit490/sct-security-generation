ARG BASE=cle-four-bank-go:20261124
FROM ${BASE}
RUN set -eu; \
    printf '%s  %s\n' 'c9bd0419f77efb3b5d3a691fda04e265f740ad8dc195f0b56003cdeac92e9a34' '/work/node_modules/sqlite3/build/Release/node_sqlite3.node' | sha256sum -c -; \
    mkdir -p /opt/issta-sqlite/node_modules; \
    cp -a /work/node_modules/sqlite3 /work/node_modules/bindings /work/node_modules/file-uri-to-path /opt/issta-sqlite/node_modules/
ENV NODE_PATH="/opt/issta-sqlite/node_modules:/usr/local/lib/node_modules:/usr/lib/node_modules"
