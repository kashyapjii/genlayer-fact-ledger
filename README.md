# FactLedger — on-chain fact-checks with quote-grounded verdicts

Contract [`contracts/fact_ledger.py`](contracts/fact_ledger.py) (`FactLedger`) on GenLayer studionet at
[`0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55`](https://explorer-studio.genlayer.com/address/0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55)
· [open in Studio](https://studio.genlayer.com/?import-contract=0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55)

A public registry of factual claims — *"Python 3.12.0 was released on 2 October 2023"*, *"Team X won the
2026 final"*, *"Protocol Y's mainnet launched in Q3"* — where every verdict is produced by GenLayer
validators reading the cited web sources, and **every piece of evidence is a verbatim quote that each
validator checks against its own copy of the page.**

LLM fact-checkers have one fatal weakness: they invent evidence. FactLedger makes that impossible to
put on-chain. The model only labels each source (`SUPPORTS` / `REFUTES` / `NOT_ADDRESSED`) and must
copy the sentence that proves it; plain Python then verifies the quote is really on the page, derives the
verdict, and validators refuse any leader whose quotes they cannot find themselves.

Other contracts and dApps can read a compact, versioned `verdict_of(id)` — a primitive for content
moderation, prediction-market resolution evidence, grant/quest claims, news provenance, or DAO
proposals that cite facts.

## Lifecycle

| # | Step | Who | Method |
|---|------|-----|--------|
| 1 | **Register** a claim (15-400 chars), optional scope/context ("as of Dec 2026"), 1-4 https sources | anyone | `submit_claim(text, context, sources)` → id |
| 2 | **Check** it: consensus fact-check over the live sources | **anyone** | `check(id)` |
| 3 | **Challenge** with extra / counter-evidence (max 4 sources); stored verdict is flagged `stale` | anyone | `add_source(id, url)` |
| 4 | **Re-check** after a 10-minute cooldown; every recorded verdict is kept in a history (last 10) | anyone | `check(id)` |

Views: `get_claim(id)` (verdict, per-source stance + quote, rationale, history), `verdict_of(id)`
(`{verdict, checked_at, stale, checks}` for other contracts), `find_claim(text, context)` (dedup lookup),
`claim_count()`, `list_claims(start, limit)`.

Verdicts: `UNCHECKED → TRUE | FALSE | DISPUTED | UNVERIFIABLE`. A check where no source could be read
returns `INCONCLUSIVE` and is **not** recorded (the previous verdict stays; retry later).

Duplicate claims are refused: text + context are normalised (case, punctuation, whitespace, unicode quotes
and dashes) into a key, so `"python 3.12.0 WAS released on October 2, 2023 "` hits the existing claim.

## How consensus is used

`check()` runs one non-deterministic block through **`gl.vm.run_nondet_unsafe(leader_fn, validator_fn)`**:

| | Leader | Validators |
|---|---|---|
| Fetch | `gl.nondet.web.render(url, mode="text")` per source (8k chars) | re-fetch independently |
| Unreachable | failed / near-empty page → `UNREACHABLE` | same |
| Injection | page containing injection markers (`ignore previous`, `system prompt`, `<<<`, …) → `TAINTED`, **excluded** before the model sees it | same |
| Assess | `gl.nondet.exec_prompt` → per source `{stance, quote}`; strict own parser (fenced JSON ok), one retry, then `MALFORMED_ASSESSMENT` (never locked in) | re-assess |
| **Ground** | deterministic: the normalised quote (≥12 chars) must be a substring of the normalised page, else the stance becomes `UNGROUNDED` and is discarded | same |
| Decide | deterministic: only supports → `TRUE`; only refutes → `FALSE`; both → `DISPUTED`; none → `UNVERIFIABLE`; nothing readable → `INCONCLUSIVE` | same |
| **Agree?** | — | (1) shape + consistency check: the verdict must follow from the stances and every decisive stance must carry a quote; (2) **verdict identical**; (3) **no source flips** between SUPPORTS and REFUTES, even if the verdict matches; (4) **every quote the leader cites is present in the validator's own copy of that page** |
| Leader error | — | always rejected → leader rotation |

Only structured data leaves the non-deterministic block: `{verdict, stances[], quotes[], rationale ≤400}`.

### Why this equivalence design

* **The model labels, the contract decides.** Verdict aggregation is plain Python on the grounded
  stances, so a persuasive rationale can't move the outcome.
* **Evidence is verified, not trusted.** A hallucinated or paraphrased quote is dropped by the leader's
  own grounding step, and a leader that forges a quote (or edits the result) is rejected because the
  validator can't find that quote in the page it fetched.
* **Agreement where it matters, freedom where it doesn't.** Validators may pick different quotes,
  phrase the rationale differently, or be unsure about one source (`NOT_ADDRESSED` vs `SUPPORTS`) — as
  long as the verdict is the same and no source is read as saying the opposite. That keeps honest
  validators converging without forcing byte-identical LLM output (a strict-equality check would fail
  almost every time).
* **Prompt-injection defence in depth:** injected pages are excluded deterministically, the claim itself is
  screened, untrusted text is fenced with `<<< >>>` markers that are neutralised inside the data, and the
  prompt tells the model to judge only from the sources.
* **Fail safe.** Unreadable sources give `INCONCLUSIVE` (no LLM call, nothing recorded); malformed model
  output reverts instead of writing a verdict.

## Live on studionet

Deployed `0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55` (deploy tx
`0xaf40073a8efd260ca29dbf436468115b8ec98742368eacfbdfa080e180f50381`), then two real end-to-end checks
against live python.org pages, both `MAJORITY_AGREE` / `FINISHED_WITH_RETURN`:

| Claim | Sources | Verdict | Grounded evidence |
|---|---|---|---|
| #0 "Python 3.12.0 was released on October 2, 2023." | python.org release page, PEP 693 | **TRUE** | S1 SUPPORTS "Release date: Oct. 2, 2023"; S2 SUPPORTS "3.12.0 final: Monday, 2023-10-02" |
| #1 "Python 3.12.0 was released in March 2021." | PEP 693 | **FALSE** | S1 REFUTES "3.12.0 final: Monday, 2023-10-02" |

Check txs: `0xbfbb94401d3b421b8ea41c5d73b307390dea6fe81fe232fdce39f7052b722764` (claim #0),
`0x6632f4962176494f65a1b7a9372e01459da064ab822d005d836d5bed39aadcd6` (claim #1).
Full record in [`deploy/e2e-result.json`](deploy/e2e-result.json).

## Use it

genlayer-py:

```python
from genlayer_py import create_client
from genlayer_py.chains import studionet
c = create_client(chain=studionet, account=my_account)
ADDR = "0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55"
c.write_contract(address=ADDR, function_name="submit_claim",
                 args=["<claim>", "", ["https://source-1", "https://source-2"]], value=0)
c.write_contract(address=ADDR, function_name="check", args=["<id>"], value=0)
c.read_contract(address=ADDR, function_name="get_claim", args=["<id>"])
```

Or open it in [GenLayer Studio](https://studio.genlayer.com/?import-contract=0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55)
and call the methods from the UI.

From another Intelligent Contract, read `verdict_of(id)` and act only on `TRUE` / `FALSE` with
`stale == False`.

Tips for good claims: one checkable fact per claim, specific dates/numbers/names, primary sources (official
release notes, registries, results pages) rather than aggregators, and a `context` when the claim is
time- or place-bound.

## Tests & lint

```bash
pip install -r requirements.txt
pytest -q                                   # 22 passed (gltest direct mode, web + LLM mocked)
genvm-lint check contracts/fact_ledger.py   # ✓ Lint passed, ✓ Validation passed
```

The direct-mode suite covers registration/validation, normalised dedup, all four verdicts, hallucinated
quote rejection, tolerant grounding (case/whitespace/punctuation), injected + unreachable sources,
INCONCLUSIVE not recorded, malformed / fenced model output, cooldown + counter-evidence + stale flag +
history, the source cap, and the validator side: agreement despite different wording/quotes, rejection
on a different verdict, on a SUPPORTS↔REFUTES flip with the same verdict, on a quote missing from the
validator's own page, and on forged or internally inconsistent leader results.

`deploy/deploy_studionet.py <key-file>` deploys to studionet; `deploy/e2e.py <step>` reproduces the live run
(key path in `GL_KEY`). Keys are throwaway studionet keys and are git-ignored.

## Limits

* Sources are read as rendered text, first 8,000 characters each — link to the specific page that states
  the fact.
* A claim that needs reasoning across many documents, or knowledge not in the sources, ends as
  `UNVERIFIABLE` by design.
* Studionet is a test network; no real funds are involved.

MIT licensed.
