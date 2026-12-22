# Data Quality Findings

This document records real data-quality issues observed in the Tunisianet source data during the crawl.

The raw source data is preserved as received. The pipeline does not automatically correct ambiguous source information. Instead, detected inconsistencies are documented and handled through deterministic validation or downstream transformation rules where appropriate.

---

## DQ-01 — Duplicate Product Names with Distinct IDs and Prices

### Observation

Some products share exactly the same product name while having different product IDs and, in some cases, different prices.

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

The pipeline does not automatically remove prefixes such as `copie de`, because doing so would modify source data based on an assumption.

The issue is documented and can later be addressed through an explicit normalization rule if confirmed by the data owner.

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

The mismatch is therefore flagged as a source data-quality issue rather than automatically corrected.

### Evidence

![Apple product with MSI URL metadata](docs/images/dq-03-url-image-mismatch.png)

---

## Additional Data Quality Observations

The data audit identified several additional inconsistencies that were considered less critical than the three primary issues above.

These include:

- inconsistent capitalization and accent usage such as `Écran`, `Ecran`, and `ECRAN`;
- repeated brand names inside product titles;
- probable duplicate or near-duplicate products;
- spelling inconsistencies in some product names;
- inconsistent textual formatting across catalog entries.

These observations were retained as supporting findings but are not used as the three primary data-quality cases.

---

## General Handling Strategy

The pipeline follows a raw-data preservation strategy:

```text
Source data
    ↓
Schema validation
    ↓
Raw storage without semantic correction
    ↓
Data-quality detection
    ↓
Deterministic downstream normalization
```

Source values are not silently corrected.

Automatic transformations are only applied when the rule is deterministic, reproducible, and documented. Ambiguous problems are preserved and reported rather than guessed.