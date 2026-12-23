\set ON_ERROR_STOP on
\ir schema.sql
\ir seed.sql
\ir migration.sql
SET search_path = furniture, public;
\ir indexes.sql
\ir upgrade.sql
