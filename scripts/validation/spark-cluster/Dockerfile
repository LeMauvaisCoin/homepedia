FROM apache/spark:3.5.5-python3

USER root
RUN pip install --no-cache-dir pandas==2.0.3 pyarrow==14.0.2 \
    && mkdir -p /opt/spark/events \
    && chown spark:spark /opt/spark/events
USER spark
