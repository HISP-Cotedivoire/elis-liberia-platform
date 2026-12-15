# Production image for Kubernetes: the official Bika LIMS image, with the senaite.lis2a and
# liberia.lis add-ons installed by buildout here, at build time. No change to Bika itself:
# the same add-ons as ADDONS/SOURCES in ../docker-compose.yml, but a container starts Zope
# (or ZEO) directly in about a minute and never needs GitHub at startup.
#   docker build -f prod/Dockerfile --build-arg LIBERIA_LIS_REV=v2.2.0 -t bikalims-liberia:4.2.1-prod .
ARG BIKA_VERSION=v4.2.1
FROM bikalims/bikalims:${BIKA_VERSION}

# liberia.lis: a tag of github.com/HISP-Cotedivoire/liberia.lis
ARG LIBERIA_LIS_REV=v2.2.0
# senaite.lis2a: the commit liberia.lis is tested with (2.x branch)
ARG SENAITE_LIS2A_REV=45b08eb383999be71c7042362e65ee0fd6ae57e0

USER root
WORKDIR /home/senaite/senaitelims
COPY prod/buildout-prod.cfg /tmp/buildout-prod.cfg

# The build runs as root, the git repositories of src/ belong to senaite: without
# safe.directory, git refuses to work there and mr.developer fails.
# chown only what buildout (run as root) created: a chown -R would copy the whole
# installation into a new layer and double the image size.
RUN git config --global --add safe.directory '*' \
 && sed -e "s/@LIBERIA_LIS_REV@/${LIBERIA_LIS_REV}/" \
        -e "s/@SENAITE_LIS2A_REV@/${SENAITE_LIS2A_REV}/" \
        /tmp/buildout-prod.cfg > buildout-prod.cfg \
 && rm /tmp/buildout-prod.cfg \
 && buildout -N -c buildout-prod.cfg \
 && grep -q "<zeoclient>" parts/instance/etc/zope.conf \
 && grep -q "senaite.lis2a" bin/instance \
 && grep -q "liberia.lis" bin/instance \
 && grep -q "^version = \"${LIBERIA_LIS_REV#v}\"" src/liberia.lis/setup.py \
 && rm -f parts/instance/inituser custom.cfg \
 && rm -rf /home/senaite/buildout-cache \
 && mkdir -p /data \
 && find /home/senaite /data -not -user senaite -exec chown senaite:senaite {} +

# after buildout: changing the start script does not re-run buildout
COPY --chmod=755 prod/elis-run.py /usr/local/bin/elis-run

LABEL org.opencontainers.image.title="bikalims-liberia" \
      org.opencontainers.image.description="Official Bika LIMS image + senaite.lis2a + liberia.lis (built for Kubernetes)"

USER senaite
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/elis-run"]
CMD ["instance"]
