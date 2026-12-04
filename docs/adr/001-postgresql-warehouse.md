# Use PostgreSQL as the local warehouse

**Status** Accepted

SQLite proved that the collector could obtain and retain real samples. The next consumers, dbt and FastAPI, need independent connections and database-level access control.

Use a dedicated PostgreSQL 16 Compose service with a named volume and an internal network. Apply the initial migration on first initialization. Keep administrative credentials with the database service and run ingestion with a separate writer account. Grant the reader only query access to the raw tables. Retain the SQLite command and its database for the first collection checkpoint.

Store validity and retrieval instants independently. A composite primary key makes repeated collection of the same city, source and validity time idempotent. Persist source readings as JSONB at the raw layer so downstream transformation models can expose typed fields without modifying the original payload representation.
