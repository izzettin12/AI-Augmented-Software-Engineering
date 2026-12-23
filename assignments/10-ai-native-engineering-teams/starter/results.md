| Route | Model | n | p50 latency (s) | mean latency (s) | max (s) | mean cost / req (USD) | total cost (USD) | fallbacks | failures | accuracy |
|---|---|---|---|---|---|---|---|---|---|---|
| easy -> EASY_MODEL | `ollama/llama3.2:3b` | 10 | 0.3 | 1.34 | 10.66 | 0.000006 | 0.000059 | 0 | 0 | 10/10 |
| hard -> HARD_MODEL | `ollama/llama3.1:8b` | 10 | 41.36 | 39.64 | 41.87 | 0.000705 | 0.007051 | 0 | 0 | n/a |
| baseline easy -> HARD | `ollama/llama3.1:8b` | 10 | 0.57 | 0.61 | 0.86 | 0.000016 | 0.000162 | 0 | 0 | 9/10 |

Latency and token counts are measured. Local (ollama/*) costs are ESTIMATES: real
token usage priced at the hosted tier in gateway_app.PRICE_AS.

- Routed policy, 20 requests (10 easy + 10 hard): **$0.007110**
- Always-strong, same 20 requests: **$0.007213**
- Saving from routing: **1.4%**
