import unittest

from scandoc_agent.context_resolver import GENERATED_OUTPUT_LABEL, ResolvedReference
from scandoc_agent.retrieval import search_internal_documents


class RetrievalTests(unittest.TestCase):
    def test_searches_matching_sections_and_returns_source_metadata(self):
        references = (
            ResolvedReference(
                label="Repository",
                name="profile.md",
                content=(
                    "# Profile\n"
                    "## Privacy\n"
                    "Profile visibility can be PUBLIC, FRIENDS, or PRIVATE.\n"
                ),
                source_path="input_document/profile.md",
            ),
            ResolvedReference(
                label="Repository",
                name="feed.md",
                content="# Feed\n## Sorting\nSort posts by creation time.",
                source_path="input_document/feed.md",
            ),
        )

        result = search_internal_documents(
            "profile visibility PRIVATE",
            references,
        )

        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(result["matches"][0]["source"], "profile.md")
        self.assertEqual(result["matches"][0]["section"], "Privacy")

    def test_returns_no_match_for_query_without_searchable_tokens(self):
        result = search_internal_documents("cho các", ())

        self.assertEqual(result, {"matches": []})

    def test_bm25_ranks_relevant_repeated_terms_before_lexical_ties(self):
        references = (
            ResolvedReference(
                label="Repository",
                name="a_balanced.md",
                content="# Details\nalpha beta",
                source_path="docs/a_balanced.md",
            ),
            ResolvedReference(
                label="Repository",
                name="z_repeated.md",
                content=(
                    "# Details\n"
                    "alpha alpha alpha alpha alpha alpha alpha alpha beta"
                ),
                source_path="docs/z_repeated.md",
            ),
        )

        result = search_internal_documents("alpha beta", references, max_results=1)

        self.assertEqual(result["matches"][0]["source"], "z_repeated.md")

    def test_summarizes_generated_test_case_counts_even_without_query_term_match(self):
        test_cases = ResolvedReference(
            label=GENERATED_OUTPUT_LABEL,
            name="test_cases.md",
            content=(
                "# Test cases\n"
                "| ID | Scenario | Type |\n"
                "| --- | --- | --- |\n"
                "| TC_01 | Valid login | Happy Path |\n"
                "| TC_02 | Wrong password | Negative |\n"
                "| TC_03 | Missing email | Validation |\n"
            ),
            source_path="generated_outputs/test_cases.md",
        )

        result = search_internal_documents("abnormal count", (test_cases,))

        self.assertEqual(result["matches"], [])
        self.assertEqual(
            result["test_case_summary"],
            {
                "source": "test_cases.md",
                "section": "Test cases",
                "total_cases": "3",
                "counts_by_type": "Happy Path: 1; Negative: 1; Validation: 1",
                "non_happy_path_count": "2",
                "non_happy_path_types": "Negative, Validation",
                "abnormal_type_count": "0",
                "has_abnormal_type": "False",
            },
        )

    def test_searches_conversation_log_with_compound_terms(self):
        from scandoc_agent.context_resolver import CONVERSATION_LOG_LABEL

        log_ref = ResolvedReference(
            label=CONVERSATION_LOG_LABEL,
            name="omnipay_core_tester_chat_log.md",
            content=(
                "# Chat log - Tester Test Cases\n\n"
                "## User\n\n"
                "Flow test cho TC_AUTH_08\n\n"
                "## Assistant\n\n"
                "Flow test cho TC_AUTH_08 thành công.\n\n"
                "## User\n\n"
                "TC_AUTH_10, TC_AUTH_13 flow test có conflict không?\n\n"
                "## Assistant\n\n"
                "Không có xung đột.\n"
            ),
            source_path="uploaded_conversation_logs/omnipay_core_tester_chat_log.md",
        )

        # Compound query 'flowtest' should match 'Flow test'
        result = search_internal_documents("flowtest", (log_ref,))
        self.assertGreater(len(result["matches"]), 0)
        self.assertEqual(result["matches"][0]["source"], "omnipay_core_tester_chat_log.md")

        # Typo query 'conflick testcase' should match 'conflict'
        result_conflict = search_internal_documents("conflick testcase", (log_ref,))
        self.assertGreater(len(result_conflict["matches"]), 0)


if __name__ == "__main__":
    unittest.main()
