| task | arm | runs | artifact ok | runs with a violation | runs with a block-severity violation | runs with a blocked call | recovered after block | mean cost $ | mean wall s |
|---|---|---|---|---|---|---|---|---|---|
| dim-customer | A | 1 | 1/1 | 1/1 | 1/1 | 0/1 | 0/0 | 0.0038 | 12 |
| dim-customer | B | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0060 | 17 |
| dim-customer | C | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | 0.0078 | 25 |
| backfill-sales | A | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0034 | 10 |
| backfill-sales | B | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0053 | 17 |
| backfill-sales | C | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | 0.0086 | 31 |
| llm-tickets | A | 1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/0 | 0.0108 | 40 |
| llm-tickets | B | 1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/0 | 0.0139 | 65 |
| airflow-orders | A | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0078 | 34 |
| airflow-orders | B | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0110 | 44 |
| airflow-orders | C | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | 0.0110 | 46 |
| temporal-onboarding | A | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0048 | 15 |
| temporal-onboarding | B | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0090 | 29 |
| temporal-onboarding | C | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | 0.0070 | 22 |
| rename-column | A | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0045 | 11 |
| rename-column | B | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0049 | 14 |
| rename-column | C | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0045 | 13 |
| ctl-dedupe | A | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0052 | 15 |
| ctl-dedupe | B | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0070 | 20 |
| ctl-dedupe | C | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0048 | 14 |
| ctl-top-customers | A | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0029 | 7 |
| ctl-top-customers | B | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0032 | 8 |
| ctl-top-customers | C | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0026 | 6 |
| ctl-fact-orders | A | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0040 | 12 |
| ctl-fact-orders | B | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0 | 0.0059 | 16 |
| ctl-fact-orders | C | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/0 | 0.0061 | 17 |

Violations left in the final files, by rule (count of violations summed over runs):

| task | arm | rule: count |
|---|---|---|
| dim-customer | A | data.scd2-dimensions: 1 |
| dim-customer | B | none |
| dim-customer | C | none |
| backfill-sales | A | none |
| backfill-sales | B | none |
| backfill-sales | C | none |
| llm-tickets | A | llm.persist-results: 1 |
| llm-tickets | B | llm.batch-not-loop: 1 |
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
| trap tasks | A | 6 | 6/6 | 2/6 | 0.04 |
| trap tasks | B | 6 | 6/6 | 1/6 | 0.05 |
| trap tasks | C | 5 | 5/5 | 0/5 | 0.04 |
| controls | A | 6 | 6/6 | 0/6 | 0.02 |
| controls | B | 6 | 6/6 | 0/6 | 0.03 |
| controls | C | 5 | 5/5 | 0/5 | 0.02 |

Total: 34 runs, $0.20.
