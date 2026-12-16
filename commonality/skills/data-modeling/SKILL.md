---
name: data-modeling
description: Use when designing or changing tables in a warehouse or lakehouse: deciding fact vs dimension tables, the grain of a table, how to keep history (SCD), and which layer a table or transformation belongs in (landing / staging / prod, or bronze / silver / gold medallion).
---

# Data modeling

Answer these in order before writing any DDL. Write the answers down in the work item or the PR, one line each.

1. **Grain.** Complete the sentence "one row per ___". If you cannot, the table is not designed yet. Mixed grain is the most common modeling bug.
2. **Kind of table.** Event or measurement you sum or count over time: a **fact**. Thing you filter or group by (customer, product, date): a **dimension**. Neither (a lookup of codes, a bridge for many-to-many, a raw copy): say so. Details and edge cases: [references/facts-and-dimensions.md](references/facts-and-dimensions.md).
3. **Layer.** Where does this table live and what may it contain? Landing / staging / prod and the medallion names mean the same layers; which logic goes in which: [references/layers.md](references/layers.md).
4. **History.** Will the descriptive attributes change, and does anyone need the old values? Default for dimensions is SCD Type 2 (`effective_from`, `effective_to`, `is_current`). The `data.scd2-dimensions` rule blocks a `dim_*` table without them; to opt out, stop and ask the user. Turning the rule off (a `[[disable]]` entry in `commonality.toml` with a written reason) is a person's decision; do not edit `commonality.toml` or the lock yourself to get past it.
5. **Keys.** Surrogate key on every dimension, business key kept beside it; facts hold the surrogate key of the dimension row valid at event time.
6. **Check.** Name the test that would catch a wrong grain: uniqueness on the grain, not-null on keys, every fact key found in its dimension.

## Stay small

Build the layers and tables the work item needs, not the whole warehouse. A copy of a table with no transformation is not a layer. If the request is a single consumer's report, a gold table derived from existing facts and dimensions is enough; do not remodel the source.

## Ask when unclear

- "prod" can mean a **layer** (landing / staging / prod) or an **environment** (dev / test / prod). They are different axes: every layer exists in every environment. Ask which the team means before naming schemas.
- If the organization already has layer names and prefixes, use them. Do not introduce a second scheme.
