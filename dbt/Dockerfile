FROM python:3.13.18-slim-trixie
WORKDIR /project
RUN pip install --no-cache-dir 'dbt-core==1.9.11' 'dbt-postgres==1.9.1'
USER 65532:65532
ENTRYPOINT ["dbt"]
