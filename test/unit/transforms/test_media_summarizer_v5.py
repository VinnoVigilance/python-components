"""Contract checks for exact, adaptive CPU news highlights."""
import html
import unittest
from intelligence.summary.mediaSummarizer import Summarizer, sentence_split, normalize


class NewsHighlightTests(unittest.TestCase):
    def check_source(self, body, result):
        self.assertEqual(result.summary, " ".join(result.selected_sentences))
        self.assertEqual(result.selected_indices, sorted(set(result.selected_indices)))
        for sentence, (a, b) in zip(result.selected_sentences, result.source_spans):
            self.assertIn(sentence, normalize(html.unescape(body)))
            self.assertEqual(sentence, normalize(result.cleaned_text[a:b]))

    def test_abbreviations_and_amounts_remain_intact(self):
        body = "Dr. Maria A. Cruz and Atty. Jose B. Santos inspected Alpha Inc. The loss was approx. Php 3,500.00. Ma. Cristina Roque announced the findings."
        parts = sentence_split(body)
        self.assertEqual(len(parts), 3)
        self.assertIn("Dr. Maria A. Cruz", parts[0])
        self.assertIn("approx. Php 3,500.00.", parts[1])
        self.assertTrue(parts[2].startswith("Ma. Cristina"))

    def test_final_outcome_kept_with_main_event(self):
        body = "The police arrested Daniel Brown on suspicion of fraud. Investigators examined documents and interviewed several witnesses. Brown initially pleaded not guilty to the charges. The court later acquitted Daniel Brown after reviewing the evidence. Officials thanked the investigators and praised their unwavering commitment."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertIn("arrested Daniel Brown", result.summary)
        self.assertIn("acquitted Daniel Brown", result.summary)
        self.assertNotIn("thanked", result.summary)

    def test_registered_company_not_authorized_to_solicit(self):
        body = "Alpha Corporation is a company registered with the Commission. Alpha Corporation is not authorized to solicit investments from the public. Investors are advised not to invest in the scheme. For further details contact us at media@example.com."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertIn("not authorized", result.summary)
        self.assertNotIn("media@example.com", result.summary)

    def test_adaptive_count_and_order(self):
        small = "The agency launched a training programme for local officials. The programme will cover budgeting and public service."
        large = " ".join(f"The agency announced programme {i} with new training objectives and additional support for officials in district {i}." for i in range(45))
        a, b = Summarizer().summarize(small), Summarizer().summarize(large)
        self.assertGreater(b.target, a.target)
        self.check_source(large, b)

    def test_no_changed_intro_or_names(self):
        body = "Under the leadership of Director SANTOS, the NBI arrested MARIA DELA CRUZ for alleged fraud. The suspect was brought before the prosecutor for inquest proceedings."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertTrue(result.summary.startswith("Under the leadership"))
        self.assertNotIn("convicted", result.summary)

    def test_empty_or_wrong_type(self):
        self.assertEqual(Summarizer().summarize(None).status, "MISSING_BODY")
        self.assertEqual(Summarizer().summarize("  ").summary, "")
        with self.assertRaises(TypeError):
            Summarizer().summarize(17)

    def test_markup_and_footer(self):
        body = '<style>.x{display:none}</style><p>The agency arrested John Smith for alleged fraud.</p><p>The court dismissed the charges after hearing new evidence.</p><p>Media Contact: telephone 123456. Like this: Related.</p>'
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertNotIn("Media Contact", result.summary)
        self.assertNotIn("<p>", result.summary)

    def test_input_character_limit_accepts_boundary_and_reduces_one_over(self):
        body = "The agency warned José about alleged fraud."
        summarizer = Summarizer(max_input_chars=len(body))

        accepted = summarizer.summarize(body)
        self.assertEqual(accepted.summary, body)
        self.assertNotIn("OVERSIZE_INPUT", accepted.flags)
        self.check_source(body, accepted)

        reduced = summarizer.summarize(body + " ")
        self.assertEqual(reduced.status, "MANUAL_REVIEW")
        self.assertIn("LONG_INPUT_CHUNKED", reduced.flags)
        self.assertEqual(reduced.summary, body)
        self.check_source(body, reduced)

    def test_long_article_reduction_preserves_source_offsets_and_digest(self):
        import hashlib
        body = " ".join(
            f"The agency investigated company {i} for alleged fraud involving investors in district {i}."
            for i in range(80)
        )
        result = Summarizer(max_input_chars=900).summarize(body)
        self.assertTrue(result.summary)
        self.assertLessEqual(len(result.summary), 900)
        self.assertEqual(result.status, "MANUAL_REVIEW")
        self.assertEqual(result.source_sha256, hashlib.sha256(body.encode()).hexdigest())
        self.check_source(body, result)
        self.assertEqual(len(result.selected_sentences), len(result.source_spans))

    def test_unbroken_oversized_sentence_is_flagged_without_inventing_text(self):
        result = Summarizer(max_input_chars=80).summarize("x" * 81)
        self.assertEqual(result.status, "MANUAL_REVIEW")
        self.assertIn("LONG_SENTENCE_SKIPPED", result.flags)
        self.assertIn("NO_LONG_INPUT_CANDIDATE", result.flags)
        self.assertEqual(result.summary, "")

    def test_default_limit_long_article_returns_review_candidate(self):
        body = "The regulator warned investors that Alpha Company is not authorized to solicit investments. " * 1600
        self.assertGreater(len(body), 140000)
        result = Summarizer().summarize(body)
        self.assertTrue(result.summary)
        self.assertEqual(result.status, "MANUAL_REVIEW")
        self.assertIn("LONG_INPUT_CHUNKED", result.flags)
        self.check_source(body, result)

    def test_no_progress_returns_bounded_flagged_candidate(self):
        body = " ".join(f"The agency investigated company {i} for alleged fraud." for i in range(6))
        result = Summarizer(sentences=10, max_input_chars=65).summarize(body)
        self.assertTrue(result.summary)
        self.assertLessEqual(len(result.summary), 65)
        self.assertIn("CHUNK_REDUCTION_STOPPED", result.flags)
        self.assertIn("CHUNK_OUTPUT_TRUNCATED", result.flags)
        self.check_source(body, result)

    def test_oversized_sentence_does_not_hide_other_usable_sentences(self):
        body = "x" * 150 + ". The agency arrested John Smith for alleged fraud."
        result = Summarizer(max_input_chars=100).summarize(body)
        self.assertIn("arrested John Smith", result.summary)
        self.assertIn("LONG_SENTENCE_SKIPPED", result.flags)
        self.check_source(body, result)

    def test_requested_count_is_supported(self):
        body = "The agency investigated Alpha Company. The company allegedly misrepresented its financial statements. The court convicted the director. Investors received compensation."
        result = Summarizer(sentences=2).summarize(body)
        self.assertLessEqual(len(result.selected_sentences), 2)
        self.check_source(body, result)

    def test_partial_grant_retains_complete_modified_award(self):
        ruling = "WHEREFORE, the petition is partially GRANTED; the decision is hereby MODIFIED by deleting back wages and retaining separation pay."
        body = "The Labor Arbiter awarded back wages and separation pay. " + ruling + " No costs. SO ORDERD."
        result = Summarizer().summarize(body)
        self.assertIn(ruling, result.selected_sentences)
        self.assertEqual(result.status, "MANUAL_REVIEW")
        self.assertIn("RULING_CLOSURE_SPELLING_VARIANT", result.flags)
        self.check_source(body, result)

    def test_modified_decision_with_standard_closure_is_recognized(self):
        ruling = "WHEREFORE, the decision is hereby MODIFIED by deleting back wages and retaining separation pay."
        result = Summarizer().summarize(ruling + " SO ORDERED.")
        self.assertIn(ruling, result.selected_sentences)
        self.assertNotIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)

    def test_unrecognized_action_after_concluding_marker_requires_review(self):
        body = "WHEREFORE, the application shall stand over pending further directions. SO ORDERED."
        result = Summarizer().summarize(body)
        self.assertIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)
        self.assertEqual(result.status, "MANUAL_REVIEW")

    def test_concluding_marker_without_action_or_closure_requires_review(self):
        result = Summarizer().summarize("WHEREFORE, further directions will follow after the hearing.")
        self.assertIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)
        self.assertEqual(result.status, "MANUAL_REVIEW")

    def test_quotes_and_negation_preserved(self):
        body = 'The regulator said, “The company is not authorized to sell investments.” The court has not convicted any director. Investigations are ongoing.'
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertIn("not authorized", result.summary)

    def test_generic_advisory_transitions_do_not_imply_court_ruling(self):
        bodies = [
            "Accordingly, those who recruit investors may be held criminally liable in accordance with the Supreme Court decision in SEC vs. Santos.",
            "In view of the foregoing, the public is hereby informed that Alpha Company is not authorized to solicit investments.",
        ]
        for body in bodies:
            with self.subTest(body=body):
                result = Summarizer().summarize(body)
                self.assertNotIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)
                self.check_source(body, result)

    def test_generic_transition_with_local_decision_subject_requires_review(self):
        for opening in ("Accordingly", "In view of the foregoing"):
            body = opening + ", the petition shall stand over pending further directions."
            result = Summarizer().summarize(body)
            self.assertIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)
            self.assertEqual(result.status, "MANUAL_REVIEW")

    def test_closing_marker_without_supported_opening_requires_review(self):
        result = Summarizer().summarize("Further directions will follow after the hearing. SO ORDERED.")
        self.assertIn("OPERATIVE_RULING_UNRECOGNIZED", result.flags)
        self.assertEqual(result.status, "MANUAL_REVIEW")

    def test_month_abbreviation_does_not_create_date_fragment(self):
        body = "The survey was conducted Sept. 15 to 23 and published on Oct. 20. The Senate scored 48 points."
        self.assertEqual(len(sentence_split(body)), 2)

    def test_sec_as_agency_can_end_a_sentence(self):
        body = "The firm is not registered with the SEC. In view thereof, investors are advised not to invest."
        self.assertEqual(len(sentence_split(body)), 2)

    def test_bullet_items_preserve_exact_words_and_deadline(self):
        body = "Reporting Format: a. Firms may use Format 1 during the transition; b. Firms may switch to Format X earlier; and, c. From 03 January 2028 Format X is mandatory."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertIn("03 January 2028", result.summary)

    def test_website_share_prefix_removed_without_rewriting_lead(self):
        body = "Share on Facebook (Opens in new window) Facebook Share on X (Opens in new window) X The agency arrested John Smith for alleged fraud. The court dismissed the case."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertNotIn("Share on", result.summary)

    def test_short_closed_direction_is_not_lost(self):
        body = "This direction has closed. A direction issued on 25 November 2016 replaces it. This direction confirms Andrew Christie as the new commissioner."
        result = Summarizer().summarize(body)
        self.check_source(body, result)
        self.assertIn("has closed", result.summary)


if __name__ == "__main__":
    unittest.main()
