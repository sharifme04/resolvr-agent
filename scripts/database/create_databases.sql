-- Runs once, as the superuser, when the development database is first created.
-- The owner role runs migrations. The app role owns nothing, so grants and
-- row-level security apply to it.
CREATE ROLE resolvr_owner LOGIN PASSWORD 'local-owner';
CREATE ROLE resolvr_app LOGIN PASSWORD 'local-app';

CREATE DATABASE resolvr OWNER resolvr_owner;
CREATE DATABASE resolvr_test OWNER resolvr_owner;

-- Only a superuser may install this extension, so it is not in a migration.
\connect resolvr
CREATE EXTENSION vector;
\connect resolvr_test
CREATE EXTENSION vector;
