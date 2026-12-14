# V5.2.8 to V5.2.9 reviewed-set regression assessment

Compared 97 saved cleaned-assessment articles and eight saved Query 6 articles. Both algorithms received the same cleaned body and title for every article, without clipping, using hybrid/adaptive selection and a 140,000-character processing limit. Baseline code was loaded from the staged V5.2.8 source; current code was V5.2.9. Input fingerprints, code fingerprints, full before/after results, and source locations are in results.json. All 105 input/title pairs were distinct. No database writes, production code changes, test changes, or commits were made for this comparison.

## Results

- 102 articles: summary text, status and flags unchanged.
- Supreme Court 211348: the final ruling replaces an earlier Labor Arbiter award sentence. The retained final ruling deletes back wages and preserves separation pay. AUTO_CANDIDATE becomes MANUAL_REVIEW because of the recognized source spelling SO ORDERD. This addresses the observed material omission without inventing source wording. Other background and website framing remain.
- SEC_PH 1100, Extreme Hataw Enterprises: summary text unchanged; AUTO_CANDIDATE becomes MANUAL_REVIEW with OPERATIVE_RULING_UNRECOGNIZED. The trigger is an ordinary advisory sentence beginning Accordingly, followed by a conditional warning about recruiters' potential criminal liability. This is a false alarm for the operative-ruling check.
- SEC_PH 31685, Blazing Traders and Trader Online: summary text unchanged; the same routing change and flag. Ordinary advisory sentences begin In view of the foregoing and Accordingly. These are not an unrecognized operative court order. This is a false alarm.
- All 105 outputs retain exact cleaned-source sentence positions.

## Conclusion and next proposal

No newly degraded summary text was observed in this previously seen set. This is a regression comparison, not proof of general quality or an unseen factual evaluation. Existing defects in unchanged summaries remain. Two newly introduced false review alarms are a routing regression and should not be described as improvements.

Propose narrowing the uncertainty trigger for generic concluding phrases: require supporting local decision/order syntax, rather than treating every Accordingly or In view of the foregoing sentence as a court order. Preserve the safeguard for explicit WHEREFORE openings and recognized closing markers, and retain partial-grant/modified-decision recognition. Avoid using the source name to decide whether a phrase is judicial. Such a change requires approval before implementation and fresh verification of these specific false alarms plus the reviewed set.

The current 5.2.9 remains uncommitted. comparison.html shows full before/after text and routing for all three changed cases.
