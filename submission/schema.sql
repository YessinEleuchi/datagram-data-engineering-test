--
-- PostgreSQL database dump
--

\restrict TwWm9hh0MQzgeMGQrNhb91lxJbeN07NIScf92wmfCtK3ysgfC9bhgk7kh5XtOVJ

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg13+1)
-- Dumped by pg_dump version 16.16 (Debian 16.16-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: analytics; Type: SCHEMA; Schema: -; Owner: datagram
--

CREATE SCHEMA analytics;


ALTER SCHEMA analytics OWNER TO datagram;

--
-- Name: analytics_reference; Type: SCHEMA; Schema: -; Owner: datagram
--

CREATE SCHEMA analytics_reference;


ALTER SCHEMA analytics_reference OWNER TO datagram;

--
-- Name: analytics_snapshots; Type: SCHEMA; Schema: -; Owner: datagram
--

CREATE SCHEMA analytics_snapshots;


ALTER SCHEMA analytics_snapshots OWNER TO datagram;

--
-- Name: scraping; Type: SCHEMA; Schema: -; Owner: datagram
--

CREATE SCHEMA scraping;


ALTER SCHEMA scraping OWNER TO datagram;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: analytics; Type: TABLE; Schema: analytics; Owner: datagram
--

CREATE TABLE analytics.analytics (
    brand text,
    average_price numeric,
    median_rank double precision
);


ALTER TABLE analytics.analytics OWNER TO datagram;

--
-- Name: price; Type: TABLE; Schema: analytics; Owner: datagram
--

CREATE TABLE analytics.price (
    id text NOT NULL,
    product_id bigint NOT NULL,
    price numeric(12,2),
    price_old numeric(12,2),
    discount numeric(12,2),
    price_change numeric(12,2),
    created timestamp without time zone,
    updated timestamp without time zone
);


ALTER TABLE analytics.price OWNER TO datagram;

--
-- Name: price_movements; Type: TABLE; Schema: analytics; Owner: datagram
--

CREATE TABLE analytics.price_movements (
    product_id bigint,
    name text,
    brand text,
    first_price numeric,
    latest_price numeric,
    largest_drop numeric,
    price_change_count bigint
);


ALTER TABLE analytics.price_movements OWNER TO datagram;

--
-- Name: product; Type: TABLE; Schema: analytics; Owner: datagram
--

CREATE TABLE analytics.product (
    id bigint NOT NULL,
    name text,
    brand text,
    imageurl text,
    producturl text,
    created timestamp without time zone,
    updated timestamp without time zone
);


ALTER TABLE analytics.product OWNER TO datagram;

--
-- Name: ranking; Type: TABLE; Schema: analytics; Owner: datagram
--

CREATE TABLE analytics.ranking (
    id text NOT NULL,
    product_id bigint NOT NULL,
    rank integer,
    max_rank integer,
    created timestamp without time zone,
    updated timestamp without time zone
);


ALTER TABLE analytics.ranking OWNER TO datagram;

--
-- Name: brand_mapping; Type: TABLE; Schema: analytics_reference; Owner: datagram
--

CREATE TABLE analytics_reference.brand_mapping (
    raw_brand text,
    clean_brand text
);


ALTER TABLE analytics_reference.brand_mapping OWNER TO datagram;

--
-- Name: raw_data; Type: TABLE; Schema: scraping; Owner: datagram
--

CREATE TABLE scraping.raw_data (
    id bigint NOT NULL,
    run_id uuid NOT NULL,
    product_id bigint NOT NULL,
    name text NOT NULL,
    price numeric(12,2) NOT NULL,
    price_old numeric(12,2),
    brand text NOT NULL,
    rank integer NOT NULL,
    image_url text NOT NULL,
    product_url text NOT NULL,
    created timestamp without time zone NOT NULL,
    loaded_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


ALTER TABLE scraping.raw_data OWNER TO datagram;

--
-- Name: stg_raw_data; Type: VIEW; Schema: analytics; Owner: datagram
--

CREATE VIEW analytics.stg_raw_data AS
 WITH raw AS (
         SELECT raw_data.id AS raw_id,
            raw_data.run_id,
            raw_data.product_id,
            TRIM(BOTH FROM regexp_replace(replace(regexp_replace(replace(raw_data.name, chr(160), ' '::text), '\s+'::text, ' '::text, 'g'::text), ''''''::text, '"'::text), '^\s*copie de\s+'::text, ''::text, 'i'::text)) AS name,
            raw_data.price,
            raw_data.price_old,
            TRIM(BOTH FROM raw_data.brand) AS brand_raw,
            raw_data.rank,
            raw_data.image_url,
            raw_data.product_url,
            raw_data.created,
            raw_data.loaded_at
           FROM scraping.raw_data
        )
 SELECT raw.raw_id,
    raw.run_id,
    raw.product_id,
    raw.name,
    raw.price,
    raw.price_old,
    raw.brand_raw,
    COALESCE(brand_mapping.clean_brand, upper(raw.brand_raw)) AS brand,
    raw.rank,
    raw.image_url,
    raw.product_url,
    raw.created,
    raw.loaded_at
   FROM (raw
     LEFT JOIN analytics_reference.brand_mapping brand_mapping ON ((lower(raw.brand_raw) = lower(brand_mapping.raw_brand))));


ALTER VIEW analytics.stg_raw_data OWNER TO datagram;

--
-- Name: product_snapshot; Type: TABLE; Schema: analytics_snapshots; Owner: datagram
--

CREATE TABLE analytics_snapshots.product_snapshot (
    id bigint,
    name text,
    brand text,
    imageurl text,
    producturl text,
    created timestamp without time zone,
    updated timestamp without time zone,
    dbt_scd_id text,
    dbt_updated_at timestamp without time zone,
    dbt_valid_from timestamp without time zone,
    dbt_valid_to timestamp without time zone
);


ALTER TABLE analytics_snapshots.product_snapshot OWNER TO datagram;

--
-- Name: raw_data_id_seq; Type: SEQUENCE; Schema: scraping; Owner: datagram
--

CREATE SEQUENCE scraping.raw_data_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE scraping.raw_data_id_seq OWNER TO datagram;

--
-- Name: raw_data_id_seq; Type: SEQUENCE OWNED BY; Schema: scraping; Owner: datagram
--

ALTER SEQUENCE scraping.raw_data_id_seq OWNED BY scraping.raw_data.id;


--
-- Name: scrape_runs; Type: TABLE; Schema: scraping; Owner: datagram
--

CREATE TABLE scraping.scrape_runs (
    run_id uuid NOT NULL,
    source_url text NOT NULL,
    status character varying(20) NOT NULL,
    started_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    finished_at timestamp without time zone,
    records_extracted integer DEFAULT 0 NOT NULL,
    records_valid integer DEFAULT 0 NOT NULL,
    records_rejected integer DEFAULT 0 NOT NULL,
    records_loaded integer DEFAULT 0 NOT NULL,
    output_file text,
    reject_file text,
    file_hash character varying(64),
    error_message text,
    CONSTRAINT scrape_runs_status_check CHECK (((status)::text = ANY ((ARRAY['running'::character varying, 'success'::character varying, 'failed'::character varying])::text[])))
);


ALTER TABLE scraping.scrape_runs OWNER TO datagram;

--
-- Name: raw_data id; Type: DEFAULT; Schema: scraping; Owner: datagram
--

ALTER TABLE ONLY scraping.raw_data ALTER COLUMN id SET DEFAULT nextval('scraping.raw_data_id_seq'::regclass);


--
-- Name: price price_pkey; Type: CONSTRAINT; Schema: analytics; Owner: datagram
--

ALTER TABLE ONLY analytics.price
    ADD CONSTRAINT price_pkey PRIMARY KEY (id);


--
-- Name: product product_pkey; Type: CONSTRAINT; Schema: analytics; Owner: datagram
--

ALTER TABLE ONLY analytics.product
    ADD CONSTRAINT product_pkey PRIMARY KEY (id);


--
-- Name: ranking ranking_pkey; Type: CONSTRAINT; Schema: analytics; Owner: datagram
--

ALTER TABLE ONLY analytics.ranking
    ADD CONSTRAINT ranking_pkey PRIMARY KEY (id);


--
-- Name: raw_data raw_data_pkey; Type: CONSTRAINT; Schema: scraping; Owner: datagram
--

ALTER TABLE ONLY scraping.raw_data
    ADD CONSTRAINT raw_data_pkey PRIMARY KEY (id);


--
-- Name: scrape_runs scrape_runs_pkey; Type: CONSTRAINT; Schema: scraping; Owner: datagram
--

ALTER TABLE ONLY scraping.scrape_runs
    ADD CONSTRAINT scrape_runs_pkey PRIMARY KEY (run_id);


--
-- Name: raw_data uq_raw_data_run_product; Type: CONSTRAINT; Schema: scraping; Owner: datagram
--

ALTER TABLE ONLY scraping.raw_data
    ADD CONSTRAINT uq_raw_data_run_product UNIQUE (run_id, product_id);


--
-- Name: uq_scrape_runs_loaded_file_hash; Type: INDEX; Schema: scraping; Owner: datagram
--

CREATE UNIQUE INDEX uq_scrape_runs_loaded_file_hash ON scraping.scrape_runs USING btree (file_hash) WHERE (records_loaded > 0);


--
-- Name: price price_product_id_fkey; Type: FK CONSTRAINT; Schema: analytics; Owner: datagram
--

ALTER TABLE ONLY analytics.price
    ADD CONSTRAINT price_product_id_fkey FOREIGN KEY (product_id) REFERENCES analytics.product(id);


--
-- Name: ranking ranking_product_id_fkey; Type: FK CONSTRAINT; Schema: analytics; Owner: datagram
--

ALTER TABLE ONLY analytics.ranking
    ADD CONSTRAINT ranking_product_id_fkey FOREIGN KEY (product_id) REFERENCES analytics.product(id);


--
-- Name: raw_data fk_raw_data_run; Type: FK CONSTRAINT; Schema: scraping; Owner: datagram
--

ALTER TABLE ONLY scraping.raw_data
    ADD CONSTRAINT fk_raw_data_run FOREIGN KEY (run_id) REFERENCES scraping.scrape_runs(run_id);


--
-- PostgreSQL database dump complete
--

\unrestrict TwWm9hh0MQzgeMGQrNhb91lxJbeN07NIScf92wmfCtK3ysgfC9bhgk7kh5XtOVJ

