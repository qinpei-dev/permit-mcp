# When should an MCP agent call a tool?

## Independent results · 2026-12-29

[Artificial Analysis](https://artificialanalysis.ai/evaluations/when2call) evaluated 3,423 NVIDIA When2Call questions. Each model selected one of four candidate responses. AA excluded 229 ambiguous requests for clarification. All columns below refer specifically to When2Call. The [snapshot](when2call_public.json) records published measurements and derived counts. These are third-party results, **not live runs of PermitMCP**.

| Model | Correct | Accuracy | Median time per task | USD per 1M tasks | Brier score ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Gemini Decision 2](https://artificialanalysis.ai/decision-models/gemini-decision-2) | 3,274 | 95.65% | 109 ms | 107.94 | 0.0349 |
| [Celeris 1.1 Decision](https://artificialanalysis.ai/decision-models/celeris-1-1-decision) | 2,981 | 87.09% | 47 ms | 4.42 | 0.0961 |
| [Jev 1.16](https://artificialanalysis.ai/decision-models/jev-1-16) | 2,839 | 82.94% | 68 ms | 55.26 | 0.1157 |

Gemini answered 293 more questions correctly than Celeris at 62 ms higher median latency. Celeris had the lowest cost on this workload. AA prices are estimates based on task inputs at its listed rates, excluding promotional discounts. The Brier score here measures squared error between the probability assigned to the selected answer and whether it was correct.

For each model we summed the answer counts in AA's When2Call calibration bins, multiplied each bin count by its accuracy and summed the hits. Each total agreed with the published accuracy. Even the highest probability bin for Gemini contained 53 wrong answers out of 3,060. This does **not** measure the error rate at PermitMCP's confidence threshold. Keep hard denial rules and mandatory reviews in place.

## PermitMCP live comparison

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

在这 3,423 道工具调用判断题上，Gemini Decision 2 答对最多，Celeris 的中位耗时和估算费用最低。JEV 的成绩只代表这一项测试。表中的费用以百万道题为单位，不是每百万输入 token。以上数据来自 Artificial Analysis。本仓库的 60 题抽样与其筛选规则不同，不能混合排名。
