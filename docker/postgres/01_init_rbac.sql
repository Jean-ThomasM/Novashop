CREATE DATABASE airflow;
CREATE DATABASE novashop;

\connect novashop;

REVOKE ALL ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA oltp;
CREATE SCHEMA snapshots;
CREATE SCHEMA olap;

CREATE ROLE engineer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE analyst NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;

-- Utilisateurs nominatifs : identifiants lus dans l'environnement (.env)
\getenv engineer_user ENGINEER_USER
\getenv engineer_password ENGINEER_PASSWORD
\getenv analyst_user ANALYST_USER
\getenv analyst_password ANALYST_PASSWORD

CREATE USER :"engineer_user" WITH PASSWORD :'engineer_password' IN ROLE engineer;
CREATE USER :"analyst_user" WITH PASSWORD :'analyst_password' IN ROLE analyst;

GRANT CONNECT ON DATABASE novashop TO engineer;
GRANT ALL PRIVILEGES ON SCHEMA oltp, snapshots, olap TO engineer;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA oltp, snapshots, olap TO engineer;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA oltp, snapshots, olap TO engineer;

GRANT CONNECT ON DATABASE novashop TO analyst;
REVOKE ALL ON SCHEMA oltp, snapshots FROM analyst;
GRANT USAGE ON SCHEMA olap TO analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA olap TO analyst;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA oltp, snapshots, olap
    GRANT ALL PRIVILEGES ON TABLES TO engineer;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA olap
    GRANT SELECT ON TABLES TO analyst;

ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA olap
    GRANT SELECT ON TABLES TO analyst;
