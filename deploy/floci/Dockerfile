# Use the vendor binary and privilege-dropping entrypoint on a patched UBI 9 Micro.
FROM floci/floci:2.7.0@sha256:a1e100040c3930a17ac3cf475a26688bd9c11b87ddfed37a3064259312338687 AS vendor
FROM registry.access.redhat.com/ubi9/ubi-micro:9.9@sha256:1e9b608b3cc00106edbb51b396c9cc4abd7f390b1bec3dbff769afd14ec12d03
ENV FLOCI_VERSION=2.7.0 FLOCI_STORAGE_PERSISTENT_PATH=/app/data LD_LIBRARY_PATH=/app
RUN echo 'floci:x:1001:0:Floci:/app:/sbin/nologin' >> /etc/passwd
COPY --from=vendor /usr/local/bin/ /usr/local/bin/
COPY --from=vendor --chown=1001:0 /app/ /app/
WORKDIR /app
VOLUME ["/app/data"]
EXPOSE 4566
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=5 CMD ["/usr/local/bin/healthcheck.sh"]
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["/app/application", "-Dquarkus.http.host=0.0.0.0", "-Dfloci.security.allow-unsafe-network-exposure=true"]
