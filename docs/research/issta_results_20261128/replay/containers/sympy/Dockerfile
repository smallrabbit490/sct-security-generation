FROM cle-four-bank-go:20261124
COPY requirements.lock /opt/issta-1391/requirements.lock
COPY wheels/ /opt/issta-1391/wheels/
RUN /opt/audit/bin/python -m pip install --no-cache-dir --no-index --only-binary=:all: --require-hashes --find-links /opt/issta-1391/wheels -r /opt/issta-1391/requirements.lock
