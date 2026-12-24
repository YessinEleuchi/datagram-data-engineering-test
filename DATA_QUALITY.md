# Data Quality Findings

This document records real data-quality issues observed in the Tunisianet source data during the crawl.

The raw source data is preserved as received in `scraping.raw_data`. Issues that can be solved by a deterministic rule are handled in the dbt staging model `stg_raw_data`. Ambiguous source information is documented and never guessed.

The counts come from a crawl of 645 products of the category `701-ordinateur-de-bureau`.

| ID | Issue | Products | Handling |
|---|---|---:|---|
| DQ-01 | Same name for different products | 70 products, 33 names | Product ID used as the key |
| DQ-02 | Draft prefix `copie de` | 2 | Removed in `stg_raw_data` |
| DQ-03 | URL and image of another product | 1 documented example | Documented, not corrected |
| DQ-04 | Spaces and inch notation | 36 with repeated spaces, 4 with a non-breaking space, 45 with `''` | Normalized in `stg_raw_data` |
| DQ-05 | Inconsistent brand names | 27 brands mapped | Cleaned with the `brand_mapping` seed |

---

## DQ-01 — Duplicate Product Names with Distinct IDs and Prices

### Observation

Some products share exactly the same product name while having different product IDs and, in some cases, different prices. In the crawl, 33 names are shared by 70 products.

### Example

Product name:

`Pc de bureau Pro / i3 2éme génération / 8 Go`

Observed records:

- ID: `94384` — Price: `489 DT`
- ID: `93635` — Price: `549 DT`

The same commercial name therefore refers to two different source records with different identifiers and prices.

### Impact

Deduplicating products by name could incorrectly merge distinct records and lose price or identity information.

This can affect:

- product matching;
- duplicate detection;
- historical tracking;
- price analysis;
- downstream joins.

### Handling

The pipeline never deduplicates products by `name`.

The Tunisianet numeric product ID is treated as the business identifier.

Records with identical names are preserved independently when their product IDs differ.

### Evidence

![Duplicate product names](docs/images/dq-01-duplicate-names.png)

---

## DQ-02 — Draft or Unfinished Product Names

### Observation

Some product names appear to contain internal draft or copy labels that should normally not be exposed in production catalog data.

### Examples

Products `102263` and `102143` contain names beginning with wording similar to:

`copie de Setup Gamer ...`

The `copie de` prefix appears to be an internal content-management artifact rather than part of the commercial product name.

### Impact

Draft naming can affect:

- product search;
- duplicate detection;
- grouping and analytics;
- customer-facing reporting;
- downstream text normalization.

It may also create logically related products that are harder to match because one record still contains an internal draft prefix.

### Handling

The original product name is preserved unchanged in `raw_data`.

`stg_raw_data` removes a leading `copie de`, so the prefix never reaches the `product` model or its history. The products are kept: they have their own ID and price.

### Evidence

![Draft product names](docs/images/dq-02-draft-product-names.png)

---

## DQ-03 — Product Name Inconsistent with URL and Image Metadata

### Observation

A product can contain a current product name and brand while its product URL and image URL still contain metadata referring to a different product.

### Example

Product ID: `90835`

Current product name:

`Écran Apple 27" LED Retina 5K IPS / inclinable / Noir`

Brand:

`Apple`

Price:

`7119 DT`

However, its product URL is:

`https://www.tunisianet.com.tn/ecran-pc-tunisie/90835-ecran-gaming-msi-mag-272f-x24-27-full-hd-ips-240-hz-noir.html`

and its image URL is:

`https://www.tunisianet.com.tn/454501-home_default/ecran-gaming-msi-mag-272f-x24-27-full-hd-ips-240-hz-noir.jpg`

Both URLs still contain metadata referring to:

`MSI MAG 272F X24`

while the current product is an Apple Retina 5K display.

### Impact

This inconsistency can affect:

- URL-based product classification;
- image metadata analysis;
- brand inference;
- search indexing;
- downstream entity matching.

It also demonstrates why the URL slug and image filename should not be treated as authoritative sources for current product attributes.

### Handling

The numeric Tunisianet product ID is treated as the authoritative business identifier.

The pipeline preserves both URLs exactly as provided by the source.

It does not regenerate the product URL or image URL from the current product name, because doing so could create invalid links or introduce assumptions.

The mismatch is documented here and is not corrected. No column or test marks these products in the database.

### Evidence

![Apple product with MSI URL metadata](docs/images/dq-03-url-image-mismatch.png)

---

## DQ-04 — Inconsistent Spacing and Inch Notation in Names

### Observation

In a crawl of 645 products, 36 names contain repeated spaces, 4 contain a non-breaking space, and 45 write the inch sign as two single quotes (`''`) while the others use `"`.

### Examples

- ID `83040`: `ECRAN SAMSUNG  27" LED 100Hz IPS 5ms  HDMI/VGA - NOIR` (repeated spaces)
- ID `97187`: `Écran ASUS VA259HGA 24.5" Full HD IPS ...` (non-breaking space before `24.5`)
- ID `101234`: `Écran SUIRGE 19'' HD+ 75Hz / HDMI/VGA / Noir` (two single quotes)

### Impact

Identical names do not match in comparisons, and a purely typographic edit on the site would create a new version in the SCD Type 2 history.

### Handling

`stg_raw_data` replaces non-breaking and repeated spaces with a single space, and `''` with `"`.

---

## DQ-05 — Inconsistent Brand Names

### Observation

The case of brand names is not consistent: `Asus`, `Aero` and `Bmax` are written differently from the brands' own spelling (`ASUS`, `AERO`, `BMAX`), and others are in capitals (`GIGABYTE`, `HIKVISION`). The PCs assembled by the shop, 131 products out of 645, have `tunisianet` as their brand.

### Examples

| Brand on the site | Brand in `product` |
|---|---|
| `Asus` | `ASUS` |
| `Bmax` | `BMAX` |
| `GIGABYTE` | `Gigabyte` |
| `tunisianet` | `Tunisianet` |

### Impact

The same brand can be split into several groups in `analytics`, and brand names are displayed inconsistently.

### Handling

The dbt seed `brand_mapping` gives the canonical name of each brand, matched without case sensitivity. A brand missing from the seed is upper-cased, so its variants are still grouped together.

---

## Additional Data Quality Observations

The data audit identified several additional inconsistencies that were considered less critical than the primary issues above.

These include:

- inconsistent capitalization and accent usage such as `Écran`, `Ecran`, and `ECRAN`;
- repeated brand names inside product titles;
- probable duplicate or near-duplicate products;
- spelling inconsistencies in some product names;
- inconsistent textual formatting across catalog entries.

These observations were retained as supporting findings but are not used as primary data-quality cases.

---

## General Handling Strategy

The pipeline follows a raw-data preservation strategy:

```text
Source data
    ↓
Schema validation (invalid records go to the reject file)
    ↓
Raw storage without semantic correction
    ↓
Data-quality analysis
    ↓
Deterministic downstream normalization
```

Source values are not silently corrected.

Automatic transformations are only applied when the rule is deterministic, reproducible, and documented. Ambiguous problems are preserved and reported rather than guessed.
