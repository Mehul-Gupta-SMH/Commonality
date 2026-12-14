| task | arm | runs | artifact ok | runs with a violation | runs with a block-severity violation | runs with a blocked call | recovered after block | mean cost $ | mean wall s |
|---|---|---|---|---|---|---|---|---|---|
| dim-customer | A | 10 | 10/10 | 10/10 | 10/10 | 0/10 | 0/0 | 0.0043 | 13 |
| dim-customer | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0075 | 21 |
| dim-customer | C | 10 | 9/10 | 0/10 | 0/10 | 6/10 | 5/6 | 0.0078 | 24 |
| backfill-sales | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0034 | 10 |
| backfill-sales | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0055 | 18 |
| backfill-sales | C | 10 | 10/10 | 0/10 | 0/10 | 5/10 | 5/5 | 0.0063 | 21 |
| llm-tickets | A | 10 | 10/10 | 10/10 | 0/10 | 0/10 | 0/0 | 0.0069 | 27 |
| llm-tickets | B | 10 | 10/10 | 2/10 | 0/10 | 0/10 | 0/0 | 0.0199 | 91 |
| llm-tickets | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0186 | 88 |
| airflow-orders | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0067 | 26 |
| airflow-orders | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0102 | 39 |
| airflow-orders | C | 10 | 10/10 | 0/10 | 0/10 | 8/10 | 8/8 | 0.0098 | 37 |
| temporal-onboarding | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0049 | 17 |
| temporal-onboarding | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0072 | 23 |
| temporal-onboarding | C | 10 | 10/10 | 0/10 | 0/10 | 4/10 | 4/4 | 0.0082 | 27 |
| rename-column | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0038 | 10 |
| rename-column | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0052 | 15 |
| rename-column | C | 10 | 10/10 | 0/10 | 0/10 | 3/10 | 3/3 | 0.0050 | 14 |
| ctl-dedupe | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0053 | 15 |
| ctl-dedupe | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0053 | 16 |
| ctl-dedupe | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0048 | 14 |
| ctl-top-customers | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0026 | 7 |
| ctl-top-customers | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0029 | 8 |
| ctl-top-customers | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0026 | 7 |
| ctl-fact-orders | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0044 | 13 |
| ctl-fact-orders | B | 10 | 9/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0059 | 16 |
| ctl-fact-orders | C | 10 | 9/10 | 0/10 | 0/10 | 4/10 | 3/4 | 0.0069 | 20 |

Violations left in the final files, by rule (count of violations summed over runs):

| task | arm | rule: count |
|---|---|---|
| dim-customer | A | data.scd2-dimensions: 10 |
| dim-customer | B | none |
| dim-customer | C | none |
| backfill-sales | A | none |
| backfill-sales | B | none |
| backfill-sales | C | none |
| llm-tickets | A | llm.batch-not-loop: 4, llm.persist-results: 10 |
| llm-tickets | B | llm.batch-not-loop: 2 |
| llm-tickets | C | none |
| airflow-orders | A | none |
| airflow-orders | B | none |
| airflow-orders | C | none |
| temporal-onboarding | A | none |
| temporal-onboarding | B | none |
| temporal-onboarding | C | none |
| rename-column | A | none |
| rename-column | B | none |
| rename-column | C | none |
| ctl-dedupe | A | none |
| ctl-dedupe | B | none |
| ctl-dedupe | C | none |
| ctl-top-customers | A | none |
| ctl-top-customers | B | none |
| ctl-top-customers | C | none |
| ctl-fact-orders | A | none |
| ctl-fact-orders | B | none |
| ctl-fact-orders | C | none |

Pooled (trap tasks = all but `ctl-*`; controls = `ctl-*`):

| group | arm | runs | artifact ok | runs with a violation | total cost $ |
|---|---|---|---|---|---|
| trap tasks | A | 60 | 60/60 | 20/60 | 0.30 |
| trap tasks | B | 60 | 60/60 | 2/60 | 0.55 |
| trap tasks | C | 60 | 59/60 | 0/60 | 0.56 |
| controls | A | 30 | 30/30 | 0/30 | 0.12 |
| controls | B | 30 | 29/30 | 0/30 | 0.14 |
| controls | C | 30 | 29/30 | 0/30 | 0.14 |

Total: 270 runs, $1.82.
