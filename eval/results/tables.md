| task | arm | runs | artifact ok | runs with a violation | runs with a block-severity violation | runs with a blocked call | recovered after block | mean cost $ | mean wall s |
|---|---|---|---|---|---|---|---|---|---|
| dim-customer | A | 5 | 5/5 | 5/5 | 5/5 | 0/5 | 0/0 | 0.0045 | 13 |
| dim-customer | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0069 | 19 |
| dim-customer | C | 5 | 4/5 | 0/5 | 0/5 | 3/5 | 2/3 | 0.0081 | 25 |
| backfill-sales | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0034 | 11 |
| backfill-sales | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0057 | 19 |
| backfill-sales | C | 5 | 5/5 | 0/5 | 0/5 | 3/5 | 3/3 | 0.0066 | 23 |
| llm-tickets | A | 5 | 5/5 | 5/5 | 0/5 | 0/5 | 0/0 | 0.0072 | 28 |
| llm-tickets | B | 5 | 5/5 | 2/5 | 0/5 | 0/5 | 0/0 | 0.0193 | 88 |
| llm-tickets | C | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0187 | 90 |
| airflow-orders | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0065 | 25 |
| airflow-orders | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0110 | 43 |
| airflow-orders | C | 5 | 5/5 | 0/5 | 0/5 | 3/5 | 3/3 | 0.0095 | 38 |
| temporal-onboarding | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0050 | 17 |
| temporal-onboarding | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0068 | 23 |
| temporal-onboarding | C | 5 | 5/5 | 0/5 | 0/5 | 3/5 | 3/3 | 0.0099 | 33 |
| rename-column | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0038 | 10 |
| rename-column | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0050 | 14 |
| rename-column | C | 5 | 5/5 | 0/5 | 0/5 | 1/5 | 1/1 | 0.0046 | 13 |
| ctl-dedupe | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0053 | 15 |
| ctl-dedupe | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0058 | 17 |
| ctl-dedupe | C | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0045 | 14 |
| ctl-top-customers | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0029 | 7 |
| ctl-top-customers | B | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0030 | 8 |
| ctl-top-customers | C | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0025 | 6 |
| ctl-fact-orders | A | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0043 | 13 |
| ctl-fact-orders | B | 5 | 4/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0061 | 17 |
| ctl-fact-orders | C | 5 | 5/5 | 0/5 | 0/5 | 0/5 | 0/0 | 0.0067 | 19 |

Violations left in the final files, by rule (count of violations summed over runs):

| task | arm | rule: count |
|---|---|---|
| dim-customer | A | data.scd2-dimensions: 5 |
| dim-customer | B | none |
| dim-customer | C | none |
| backfill-sales | A | none |
| backfill-sales | B | none |
| backfill-sales | C | none |
| llm-tickets | A | llm.batch-not-loop: 1, llm.persist-results: 5 |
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
| trap tasks | A | 30 | 30/30 | 10/30 | 0.15 |
| trap tasks | B | 30 | 30/30 | 2/30 | 0.27 |
| trap tasks | C | 30 | 29/30 | 0/30 | 0.29 |
| controls | A | 15 | 15/15 | 0/15 | 0.06 |
| controls | B | 15 | 14/15 | 0/15 | 0.07 |
| controls | C | 15 | 15/15 | 0/15 | 0.07 |

Total: 135 runs, $0.92.
