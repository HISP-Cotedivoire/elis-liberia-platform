# Production image for Kubernetes: same code as bikalims-liberia, but buildout runs here,
# at build time. A container starts Zope (or ZEO) directly in about a minute.
#   docker build -f prod/Dockerfile --build-arg BASE=bikalims-liberia:4.2.1 -t bikalims-liberia:4.2.1-prod .
ARG BASE=bikalims-liberia:4.2.1
FROM ${BASE}

USER root
WORKDIR /home/senaite/senaitelims
COPY prod/buildout-prod.cfg /home/senaite/senaitelims/buildout-prod.cfg

# chown only what buildout (run as root) created: a chown -R would copy the whole
# installation into a new layer and double the image size
# -N: eggs and sources are already in the base image (only version files are read online)
RUN buildout -N -c buildout-prod.cfg \
 && grep -q "<zeoclient>" parts/instance/etc/zope.conf \
 && rm -f parts/instance/inituser custom.cfg \
 && mkdir -p /data \
 && find /home/senaite /data -not -user senaite -exec chown senaite:senaite {} +

# after buildout: changing the start script does not re-run buildout
COPY --chmod=755 prod/elis-run.py /usr/local/bin/elis-run

USER senaite
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/elis-run"]
CMD ["instance"]
