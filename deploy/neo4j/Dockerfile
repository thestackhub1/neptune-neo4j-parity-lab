# Keep the engine used for the parity run. Parquet bundles its own Jackson classes.
FROM neo4j:2026.10.2-community-trixie@sha256:b7e43b361ed07269cd64dc00bfc8127f61606062dcf42fbbf12527071419bcd7
RUN apt-get update && apt-get -y --no-install-recommends upgrade \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:dc20428b547c6376ae7dfa20c30a62c326b7e4ed4915ba5370ae7d7b0859408d \
    --chmod=0644 https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-jackson/1.18.2/parquet-jackson-1.18.2.jar \
    /var/lib/neo4j/lib/parquet-jackson-1.18.2.jar
RUN test -s lib/parquet-jackson-1.18.2.jar && rm lib/parquet-jackson-1.18.1.jar
