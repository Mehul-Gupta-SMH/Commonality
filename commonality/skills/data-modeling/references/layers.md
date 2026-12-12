# Layers: landing / staging / prod and medallion

These are the same idea with two sets of names. Use whichever the team already uses; do not mix them in one warehouse.

| Purpose | Landing / staging / prod | Medallion |
|---|---|---|
| Data exactly as received | **Landing** (raw) | **Bronze** |
| Cleaned, typed, deduplicated, conformed | **Staging** | **Silver** |
| Business-ready, modeled for consumers | **Prod** (marts, presentation) | **Gold** |

Some teams have four: landing, staging (typed copy), core/integration (entities, history), marts. Core is silver-side, marts are gold.

## What belongs in each

**Landing / bronze**
- Append-only, as received. Source column names and types, plus ingestion metadata (`_ingested_at`, `_source`, `_batch_id`).
- No business logic, no deduplication, no filtering. It exists so you can replay.
- Readable only by the staging jobs, not by analysts or dashboards.

**Staging / silver**
- Typed (dates are dates), deduplicated on the business key, names and units conformed, times in UTC.
- Bad rows go to a quarantine table with the reason; they are not silently dropped.
- Personal data is masked or tokenized here at the latest, before anything wider reads it.
- Entity resolution and joins that make *one clean version of a thing* (a customer across systems) happen here.
- Loads are incremental and re-runnable (`MERGE` on the key).

**Prod / gold**
- Modeled for use: facts and dimensions, or aggregates built from them. Stable names and a documented contract (owner, grain, refresh, SLA).
- Business definitions live here: the one place "active customer" or "net revenue" is computed.
- Breaking changes are versioned or announced; consumers read only this layer.

## Where does this logic go?

| Logic | Layer |
|---|---|
| Parse, cast, rename, trim | staging |
| Deduplicate on the business key | staging |
| Mask or tokenize personal data | staging (earliest point after landing) |
| Join sources into one entity | staging / core |
| Business metric or KPI definition | prod |
| Aggregate for a dashboard | prod |
| Slowly changing history (SCD2) | core or prod dimension |

## Rules of the road

- **Read only from the layer below** (or the same layer). Prod reading landing skips the cleaning and is a defect; if unavoidable, document it.
- **No backward dependencies:** landing never reads staging.
- **One job, one layer:** a pipeline that lands, cleans and models in one step cannot be re-run in parts.
- **Do not add a layer for ceremony.** A layer that copies the one below with no transformation is cost with no benefit. For a small, trivial source it is acceptable to go landing to prod with the transform documented.
- **Layers are not environments.** Dev, test and prod environments each contain all the layers. If someone says "prod table", ask whether they mean the layer or the environment.
- Make the layer visible in the name: a schema per layer (`landing.`, `staging.`, `prod.` or `bronze.`, `silver.`, `gold.`) and table prefixes such as `stg_`, `dim_`, `fact_`.
