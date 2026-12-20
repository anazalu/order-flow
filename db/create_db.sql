-- Runs once, when the Postgres container starts with an empty data folder.
-- Only the database is created here: Django migrations create the tables
-- (see back/orderapi/migrations), and db/seed_products.sql adds the products.
CREATE DATABASE orderflow_db;
