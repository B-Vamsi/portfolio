-- Optional PostgreSQL schema; init-db creates the same tables.
CREATE TABLE IF NOT EXISTS public.portfolio_content (
 id integer PRIMARY KEY, data json NOT NULL
);
CREATE TABLE IF NOT EXISTS public.portfolio_asset (
 id varchar(32) PRIMARY KEY, mime varchar(40) NOT NULL, data bytea NOT NULL
);
