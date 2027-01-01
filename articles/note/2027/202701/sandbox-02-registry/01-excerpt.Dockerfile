FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN --mount=type=bind,source=wheels,target=/wheels \
    pip install --no-index --find-links=/wheels \
    duckdb==1.4.4 polars==1.38.1 polars-runtime-32==1.38.1
ARG MARK
RUN printf '%s\n' "$MARK" >/opt/image-version.txt
