# Facts and dimensions

## Fact or dimension?

| Question | Fact | Dimension |
|---|---|---|
| What is a row? | An event or a measurement at a point in time | A thing (customer, product, store, date) |
| Mostly numeric? | Yes: measures, plus keys to dimensions | No: descriptive attributes |
| Grows how? | Fast, append-heavy | Slowly, with updates |
| Used how? | Summed, counted, averaged | Filtered, grouped, labelled |

Hard cases:

- **Order header attributes** (status, channel): descriptive, so they belong in a dimension, or a small "junk" dimension if many low-cardinality flags travel together. The order *line* is the fact.
- **A number that describes the thing** (a customer's credit limit): an attribute of the dimension. A number that is *measured at an event* (the balance on a statement date): a fact.
- **Order id on a line-item fact**: keep it on the fact as a *degenerate dimension*; it needs no table of its own.
- **Many-to-many** (a customer with several accounts): a bridge table between the dimension and the fact, not a repeated fact row.

## Types of fact table

- **Transaction:** one row per event (a payment, a click). The default. Additive over everything.
- **Periodic snapshot:** one row per entity per period (account balance per day). Use when state matters more than events.
- **Accumulating snapshot:** one row per process instance, updated as milestones happen (order placed, shipped, delivered). Several date keys, one per milestone.
- **Factless:** only keys, recording that something happened or was possible (student enrolled in course). Count rows.

## Measures

- **Additive** (sum over any dimension): amount, quantity. **Semi-additive** (not over time): balances. **Non-additive**: ratios, percentages.
- Store the parts (numerator and denominator), not the ratio; compute the ratio at query time.
- Keep the currency or unit beside the amount. Never mix units in one column.

## Dimension design

- **Surrogate key** (integer or hash) as the primary key; keep the **business key** as an attribute. Never reuse a surrogate key.
- **Conformed dimensions:** one definition of customer, product, date shared by every fact that uses it. That is what lets two facts be compared. Do not copy a dimension per project.
- **Date dimension:** build it once with calendar and fiscal attributes; facts hold a date key, not a timestamp you re-derive from each time.
- **Role-playing:** one date dimension used as order date, ship date and due date, through separate foreign keys.
- **Unknown member:** a reserved row (key -1) for facts whose dimension row has not arrived, so the join never drops facts.

## History (slowly changing dimensions)

| Type | Behaviour | Use when |
|---|---|---|
| 0 | Never changes | Fixed facts: birth date, original signup channel |
| 1 | Overwrite | Corrections, or history genuinely not needed |
| **2** | New row per change, with `effective_from`, `effective_to`, `is_current` | **Default**: reports must show things as they were |
| 3 | Extra column for the previous value | Only one prior value matters |

For Type 2, join facts to the version valid at event time:

```sql
JOIN dim_customer c
  ON c.customer_id = f.customer_id
 AND f.event_date >= c.effective_from
 AND f.event_date <  c.effective_to
```

Use an open-ended `effective_to` (such as 9999-12-31) for the current row, and `is_current = true` as a convenience filter, not as the join condition for historical facts. Late-arriving dimension changes mean re-pointing the facts that landed in between.

## Anti-patterns

- Two grains in one table (header and line amounts together): totals double count.
- Measures stored in a dimension, or long descriptive text repeated on every fact row.
- Joining two facts directly: the many-to-many join multiplies rows. Aggregate each fact to a shared conformed dimension first, then combine.
- Snowflaking every attribute into its own table "for normalization". Keep dimensions denormalized unless a sub-dimension is shared or huge.
- Using a Type 2 dimension's natural key as the fact's foreign key. The fact then points at every version.

If the integration layer uses Data Vault (hubs, links, satellites), that sits in the middle layer. Facts and dimensions are still the serving shape on top.
