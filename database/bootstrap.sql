\set ON_ERROR_STOP on
SELECT to_regnamespace('furniture') IS NULL AS fresh \gset
\if :fresh
    \ir setup.sql
\else
    \ir upgrade.sql
\endif
BEGIN;
\getenv app_password BACKEND_PASSWORD
SELECT NOT EXISTS(SELECT FROM pg_roles WHERE rolname='furniture_backend') AS new_login \gset
\if :new_login
    CREATE ROLE furniture_backend LOGIN PASSWORD :'app_password';
\endif
GRANT furniture_operator TO furniture_backend;
COMMIT;
