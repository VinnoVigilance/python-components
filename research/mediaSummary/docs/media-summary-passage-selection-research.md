# Passage-selection research, 2026-12-04

The subsequent [input-repair and eight-case comparison](media-summary-input-repair-research.md)
is now complete. It records the implemented input fixes and the remaining context
failures of the simpler capped selector. This document preserves the earlier run.

## Decision being investigated

Can the installed `qwen3.5:4b` model select sufficiently complete source passages
to improve useful article highlights within this workstation's resource limits?
The target is an acceptable overall result, not preservation of every name or
number. Minor omissions are acceptable when they do not change the main story.
Wrong-person implications, reversed outcomes, lost negation, and missing material
qualifications remain substantive defects.

This is a development comparison on six previously reviewed articles, extending
the earlier DOJ `540` and court `202803` investigation. It is not independent
validation, an estimate of population accuracy, or a production rollout.

## Method and evidence

Use the prior sentence-selection instruction and JSON structure: identity context,
main event, latest outcome, and material qualification. The model returns sentence
identifiers, and the experiment retrieves the corresponding original wording in
source order. This prevents invented wording but cannot prevent missing context,
irrelevant selection, or a misleading combination of individually accurate quotes.
The field assignments themselves also need review before any later writer uses
them as facts.

Conditions: temperature 0, seed 42, thinking disabled, context allowance 8192
tokens, output allowance 400 tokens, four threads, at most three identifiers per
field, and an instructed maximum of eight distinct identifiers overall. A token
is a model's unit of text processing; a sentence identifier is an index into this
experiment's source sentence list. The JSON schema constrains individual fields;
the overall eight-identifier limit is checked after generation.

The installed model digest, exact requests and responses, source and prompt
SHA-256 fingerprints, settings, timing, and before/after memory snapshots are in
`data/reports/summary-passage-selection-2026-12-04/`. SHA-256 fingerprints detect
changes in the recorded bytes. Memory snapshots do not measure peak usage.
Research reports are Git-ignored and require separate preservation when moving
machines; this document is the durable repository record.

Inputs were recovered from the preserved 48-article HTML review because the
original Desktop CSV is missing. V5.2 comparisons use its saved candidate output
from that same review collection. The six bodies have recorded recovery hashes;
no matching historical inference-input hashes were found for these six. Do not
claim an exact repeat of an earlier six-article model run.

## Acceptance and integration boundary

Review main actors and roles, outcome, relevant qualifications and warnings,
material figures, passage coherence, length, and cost separately. A minor missing
detail does not automatically make an otherwise useful extract unacceptable.
Valid JSON and exact source wording are mechanical checks, not factual acceptance.
Report sentence-budget overruns separately from substantive content defects.

The existing production candidate remains V5.2. No model selection or writing
stage is integrated by this experiment. A later writing stage would take selected
evidence and produce readable highlights; it would need its own checks because
rewriting can change attribution, legal status, or numerical relationships.

## Results

All six original requests completed successfully. Each returned valid identifiers
and valid per-field JSON. Five met the global eight-identifier budget; the SEC
advisory did not. Four outputs are qualitatively usable for an overview under the
practical rubric. This four-of-six judgment is about known development examples,
not an accuracy estimate or a statistically validated acceptance rate.

| Record | Main review finding | Passages / words | Seconds |
| --- | --- | --- | --- |
| NBI `32493` | Usable; all three suspects and allegation context retained; verbose, with little benefit over V5.2 | 7 / 241 | 37.6 |
| PTV `28651` | Usable; restores Genesis Oquendo's identity and separates his death from four arrests | 6 / 191 | 27.9 |
| SEC `31076` | Needs correction; loses explicit stop-investing advice and separate no-corporate-registration finding, despite overlong output | 12 / 464 | 64.0 |
| PCIJ `41` | Usable; restores all three central 2015 net-worth figures and distinguishes the other candidates' 2014 figures | 6 / 212 | 105.6 |
| GMA `179200` | Usable; retains Lawrence Solis Teves's name, acquittal, reason, bail/travel relief, amount and opposing positions | 6 / 162 | 41.7 |
| GMA `179116` | Needs correction; includes an unrelated corruption headline and a broken quote fragment | 5 / 151 | 33.9 |

Compared with saved V5.2, the main gains are named identity in `28651` and `179200`
and the central financial comparison in `41`. The NBI extract is 241 of 271 source
words: useful coverage, weak concision. V5.2 preserves the SEC advisory's key
findings and warning better. Both methods include the unrelated headline in the
port story. No material outcome reversal was observed in these six selections,
but verbatim extraction does not make the contaminated port story acceptable.
Detailed item inventories and subsidiary financial profiles were not required
when the main story was intact. The financial article's opening year comparison
is retained from its source; the experiment does not reconcile the source's
underlying declarations independently.

The six calls took 310.7 seconds in total (about 5.2 minutes). Available RAM before
the batch was approximately 5.2 GiB after the user closed Chrome. The lowest
post-request snapshot was 1.62 GiB available; this is not a measured peak or a
guarantee under concurrent application load. The longest article took 105.6
seconds. This is feasible for a bounded local research batch, but the cost does
not establish an advantage for routine processing. V5.2 was not freshly timed, so
no precise speed ratio is claimed.
After the final follow-up, Ollama reported no loaded models and approximately
6.54 GiB of RAM was available. No research model was left occupying memory.

### One focused SEC revision

One additional request used a single `selected_ids` array, with its eight-item cap
enforced directly by the schema, and explicit priorities for protective advice,
authorization/registration findings, principal actors, and material figures.
The exact revised prompt and output are preserved in `revision-1/` alongside the
original experiment. All other generation settings and the source stayed the same.
The revision combines a schema change and instruction changes; this experiment
does not identify their individual effects.

It returned six passages / 296 words in 49.6 seconds and restored the explicit
do-not-invest/stop-investing warning. However, it omitted the Ponzi characterization
and the distinct finding of no corporate/partnership registration, while retaining
generic legal explanation and a registration link. It is a partial improvement,
still less complete on the advisory's central findings than V5.2. It was tuned and
reviewed on this one known failure; it is not a generally validated replacement.

## Recommendation and next decisions

Keep V5.2 as the existing application candidate. The experiment demonstrates
useful potential for 4B selection, but not a dependable overall replacement or a
reliable automatic choice between V5.2 and 4B. Selecting whichever looks best
after manual review is useful for research; it is not an implemented routing rule.
Do not introduce a writing stage yet: it cannot recover evidence the selector
omitted and would add opportunities to alter meaning.

The next bounded research package should address the demonstrated input problems
before more prompt search. Existing `clean_text` removes markup and known framing,
but does not remove this embedded `Other Stories` block. Existing `sentence_spans`
protects common abbreviations but does not include `Usec.` or `Asec.`, splitting
the port story into fragments. The model experiment deliberately used raw
recovered bodies and the historical sentence splitter to preserve the starting
conditions; it did not reuse V5.2's full cleaning/ranking pipeline.

Prefer excluding unrelated related-story elements through the existing acquisition
configuration while document structure is available, and inspect abbreviation
handling in the existing splitter rather than introducing another engine. A broad
plain-text deletion from `Other Stories` to the end would lose genuine article
content and is unsuitable. When only flattened text exists, uncertain boundaries
must be retained for review rather than silently deleting a guessed range.

After that, compare the simple capped selection contract on the same six articles
and the two prior complex DOJ/court anchors, explicitly checking that repaired
inputs and stricter limits do not remove material outcomes. Reuse existing V5.2
warning/authorization cues as candidate coverage checks before designing another
mechanism; these cues can flag risks but cannot certify semantic correctness.
Only if that bounded comparison is acceptable should a small set of previously
unreviewed articles be used for independent validation. The scope should remain
practical: main actors, outcome, material qualifications, and useful concision,
not every peripheral detail. Any later writing stage requires a separate decision.

## Review and implementation status

Open `data/reports/summary-passage-selection-2026-12-04/review.html` for the six
full-source / V5.2 / original-4B comparisons and the focused revision. `review.json`
contains the qualitative judgments and raw selection metadata. Exact input bodies
remain in the recovered JSONL collection; each request records its body hash.

Separately, application post-processing now retains available candidate text for
both `AUTO_CANDIDATE` and `MANUAL_REVIEW`, while preserving the status and flags.
The status is the review signal consumers can display as a manual-review tag;
this backend repository change does not implement a separate frontend badge.
All six saved V5.2 manual-review candidates contain text. Missing bodies and cases
where no candidate exists still have null text. Existing database rows require
reprocessing; no backfill or production job was run.

The changed Python files parsed successfully and `git diff --check` passed. No
tests were added, changed, or run, following the project's explicit workflow.
No commit, push, production model replacement, or deployment was performed.
