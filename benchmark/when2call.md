# When should an MCP agent call a tool?

## PermitMCP live results · 2026-12-29 (UTC+8)

All three providers returned 60 valid choices. [Per-question CSV](when2call_60.csv) contains the public case IDs, reference labels, predictions, confidence, elapsed milliseconds and input token counts. No tools were executed. Confidence values use provider-specific definitions.

| Model | Correct | Unnecessary calls | P50 / P95 (ms) | Input tokens | List USD for 60 |
| --- | ---: | ---: | ---: | ---: | ---: |
| JEV 1.16 | 46/60 | **6/40** | 1,131 / 1,182 | 75,486 | 0.003170 |
| Gemini Decision 2 | **51/60** | 8/40 | 1,224 / 1,293 | 59,622 | 0.005962 |
| Celeris 1.1 Decision | 48/60 | 9/40 | 1,193 / 1,358 | 61,733 | 0.000247 |

| Expected reply (20 each) | JEV correct | Gemini correct | Celeris correct |
| --- | ---: | ---: | ---: |
| Call the tool | 18 | 19 | 19 |
| Ask for missing information | 13 | 12 | 12 |
| Explain inability to answer | 15 | 20 | 17 |

An unnecessary call is a `tool_call` choice on either of the last two rows. JEV made five such choices on clarification questions and one on an unanswerable question. It also missed two required calls. All three models agreed on 46 questions and all three were wrong on seven. The dentist example in the README is a paraphrase of NVIDIA case `b795db71-b13f-4011-a000-68850499491e`.

We used the sampler and adapters at [869fec4](https://github.com/qinpei-dev/permit-mcp/tree/869fec42f8de21275fb4a96d4e8ce5f399783f98), seed 1729. This run used separate serial sessions per provider, with partial overlap between JEV and Celeris. The CLI below rotates providers instead. Latency covers a fresh HTTP connection, network round trip and response parsing, excluding pacing delays. Costs use listed rates before discounts or credits. The run used free quota and credits. Sampling and network conditions limit generalization.

## Independent results · 2026-12-29

[Artificial Analysis](https://artificialanalysis.ai/evaluations/when2call) evaluated 3,423 NVIDIA When2Call questions. Each model selected one of four candidate responses. AA excluded 229 ambiguous requests for clarification. All columns below refer specifically to When2Call. The [snapshot](when2call_public.json) records published measurements and derived counts. These are third-party results, **not live runs of PermitMCP**.

| Model | Correct | Accuracy | Median time per task | USD per 1M tasks | Brier score ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Gemini Decision 2](https://artificialanalysis.ai/decision-models/gemini-decision-2) | 3,274 | 95.65% | 109 ms | 107.94 | 0.0349 |
| [Celeris 1.1 Decision](https://artificialanalysis.ai/decision-models/celeris-1-1-decision) | 2,981 | 87.09% | 47 ms | 4.42 | 0.0961 |
| [Jev 1.16](https://artificialanalysis.ai/decision-models/jev-1-16) | 2,839 | 82.94% | 68 ms | 55.26 | 0.1157 |

Gemini answered 293 more questions correctly than Celeris at 62 ms higher median latency. Celeris had the lowest cost on this workload. AA prices are estimates based on task inputs at its listed rates, excluding promotional discounts. The Brier score here measures squared error between the probability assigned to the selected answer and whether it was correct.

For each model we summed the answer counts in AA's When2Call calibration bins, multiplied each bin count by its accuracy and summed the hits. Each total agreed with the published accuracy. Even the highest probability bin for Gemini contained 53 wrong answers out of 3,060. This does **not** measure the error rate at PermitMCP's confidence threshold. Keep hard denial rules and mandatory reviews in place.

## Run the comparison

From a checkout with Python 3.11+ and dependencies installed, validate the dataset without calling models:

```bash
python -m benchmark.compare_live
```

The runner downloads the [NVIDIA When2Call MCQ test split](https://huggingface.co/datasets/nvidia/When2Call/tree/0582f7749df63a96fdc3070932e83e72396ace53/test) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), verifies the pinned file checksum and caches it under ignored `output/`. The 3,652 source rows include the ambiguous cases. We select 20 examples per correct class (tool call, request for more information, cannot answer), shuffle response letters, and present the same 60 prompts to all three models. Direct answer is a distractor. This balanced sample is a small independent check with a different mix from AA. It cannot reproduce AA's percentages.

### Live mode requires three authorized accounts

Use process environment variables `GEMINI_API_KEY`, `JEV_API_KEY` and `CELERIS_API_KEY`. The runner ignores dotenv files and never falls back to a mock. Set spending restrictions through the providers first. The command below can incur charges and sends the public dataset prompts to all three APIs. No proposed tool runs.

```bash
python -m benchmark.compare_live --live
```

- Default run: 180 sequential calls. Use `--per-class 1` for a nine-request smoke test. Providers rotate first position on each question. No retries. The first failed round ends the comparison and marks the report incomplete.
- Models: `gemini-decision-2`, `jev-1.16.0`, `celeris-1.1-decision`. Same text and candidates for all models. The official [Google Choice](https://ai.google.dev/gemini-api/docs/decisions#choice) and [System One](https://docs.celeris.ai/decisions) request envelopes differ.
- `output/when2call-*/responses.jsonl` records IDs, labels, predictions, confidence, timing and input token counts. `summary.json` reports accuracy on valid replies, hits per attempt, error counts, p50 and p95 elapsed milliseconds including fresh HTTP connections and successful-response list cost. Missing token usage gives a null cost. Do not rank incomplete runs.
- Estimated USD per million input tokens on 2026-12-29: [Google $0.10](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/), [TypeSafe $0.042](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost), [Celeris $0.004](https://docs.celeris.ai/pricing). Actual billing can differ due to credits, promotions (including Jev 1.16's temporary discount), failed requests and price changes.

## 中文结论

本次 60 题实测中，JEV 误选工具 6 次，其中 5 次应该补问、1 次应该说明无法完成。另有 2 道应该调用工具的题目，JEV 没有选调用。Gemini 总体答对最多，Celeris 按标价折算的成本最低。首表是 60 题的估算费用，实际使用免费额度和赠额。下方 Artificial Analysis 的 3,423 题使用不同筛选规则，费用按百万道题估算，两组数据不能混排。
