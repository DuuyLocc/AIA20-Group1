import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from google.genai import errors

from scandoc_agent.context_resolver import ResolvedReference
from scandoc_agent.gemini_client import (
    MAX_CHAT_HISTORY_MESSAGES,
    GeminiGenerator,
    _parse_chat_decision,
)
from scandoc_agent.markdown_parser import parse_markdown


class GeminiClientTests(unittest.TestCase):
    def test_generate_retries_service_unavailable_then_succeeds(self):
        document = parse_markdown("# Login\nApproved login flow.", "login.md")
        response = SimpleNamespace(text="# Test cases")

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request") as reserve,
            patch("scandoc_agent.gemini_client.time.sleep") as sleep,
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            client = client_factory.return_value
            client.models.generate_content.side_effect = [
                errors.ServerError(
                    503,
                    {"error": {"message": "high demand", "status": "UNAVAILABLE"}},
                ),
                response,
            ]

            result = generator.generate("tester", document, ())

        self.assertEqual(result, "# Test cases")
        self.assertEqual(client.models.generate_content.call_count, 2)
        self.assertEqual(reserve.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_generate_hides_raw_service_error_after_retries_exhausted(self):
        document = parse_markdown("# Login\nApproved login flow.", "login.md")

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
            patch("scandoc_agent.gemini_client.time.sleep"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            client = client_factory.return_value
            client.models.generate_content.side_effect = errors.ServerError(
                503,
                {
                    "error": {
                        "message": "This model is currently experiencing high demand.",
                        "status": "UNAVAILABLE",
                    }
                },
            )

            with self.assertRaisesRegex(
                RuntimeError,
                "Gemini đang quá tải \\(503\\) khi tạo phân tích",
            ) as raised:
                generator.generate("tester", document, ())

        self.assertNotIn(
            "This model is currently experiencing high demand",
            str(raised.exception),
        )
        self.assertEqual(client.models.generate_content.call_count, 3)

    def test_chat_retries_service_unavailable_then_succeeds(self):
        response = SimpleNamespace(
            candidates=[],
            text=json.dumps(
                {
                    "answerable": True,
                    "answer": "Grounded answer.",
                    "sources": ["profile.md#Privacy"],
                }
            ),
        )
        reference = ResolvedReference(
            label="Repository",
            name="profile.md",
            content="# Profile\n## Privacy\nProfile rule.",
            source_path="input_document/profile.md",
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request") as reserve,
            patch("scandoc_agent.gemini_client.time.sleep") as sleep,
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat = client_factory.return_value.chats.create.return_value
            chat.send_message.side_effect = [
                errors.ServerError(
                    503,
                    {"error": {"message": "high demand", "status": "UNAVAILABLE"}},
                ),
                response,
            ]

            decision = generator.answer_question(
                question="Question",
                role="ba",
                role_analysis="# BA",
                references=(reference,),
            )

        self.assertTrue(decision.answerable)
        self.assertEqual(chat.send_message.call_count, 2)
        self.assertEqual(reserve.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_chat_reports_clear_error_after_retries_exhausted(self):
        reference = ResolvedReference(
            label="Repository",
            name="profile.md",
            content="# Profile",
            source_path="input_document/profile.md",
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
            patch("scandoc_agent.gemini_client.time.sleep"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat = client_factory.return_value.chats.create.return_value
            chat.send_message.side_effect = errors.ServerError(
                503,
                {"error": {"message": "high demand", "status": "UNAVAILABLE"}},
            )

            with self.assertRaisesRegex(RuntimeError, "Gemini đang quá tải \\(503\\)"):
                generator.answer_question(
                    question="Question",
                    role="ba",
                    role_analysis="# BA",
                    references=(reference,),
                )

        self.assertEqual(chat.send_message.call_count, 3)

    def test_answer_question_runs_internal_search_function(self):
        reference = ResolvedReference(
            label="Repository",
            name="profile.md",
            content="# Profile\n## Privacy\nProfiles can be private.",
            source_path="input_document/profile.md",
        )
        function_call = SimpleNamespace(
            name="search_internal_docs",
            args={"query": "profile privacy"},
        )
        function_response = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(function_call=function_call)]
                    )
                )
            ]
        )
        final_response = SimpleNamespace(
            candidates=[],
            text=json.dumps(
                {
                    "answerable": True,
                    "answer": "Hồ sơ có thể đặt ở chế độ private.",
                    "sources": ["profile.md#Privacy"],
                }
            ),
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat = client_factory.return_value.chats.create.return_value
            chat.send_message.side_effect = [function_response, final_response]

            decision = generator.answer_question(
                question="Hồ sơ private được xem thế nào?",
                role="ba",
                role_analysis="# BA analysis",
                references=(reference,),
            )

        self.assertTrue(decision.answerable)
        self.assertIn("private", decision.answer)
        self.assertEqual(decision.sources, ("profile.md#Privacy",))
        self.assertEqual(chat.send_message.call_count, 2)
        function_result = chat.send_message.call_args.args[0].function_response
        self.assertEqual(function_result.name, "search_internal_docs")

    def test_search_function_includes_generated_test_cases_output(self):
        function_call = SimpleNamespace(
            name="search_internal_docs",
            args={"query": "abnormal count"},
        )
        function_response = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(function_call=function_call)]
                    )
                )
            ]
        )
        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat = client_factory.return_value.chats.create.return_value
            chat.send_message.return_value = function_response

            decision = generator.answer_question(
                question="Trong các case trên có bao nhiêu case abnormal?",
                role="tester",
                role_analysis=(
                    "# Test cases\n"
                    "| ID | Scenario | Type |\n"
                    "| --- | --- | --- |\n"
                    "| TC_LOGIN_01 | Login success | Happy Path |\n"
                    "| TC_LOGIN_02 | Invalid password | Negative |\n"
                    "| TC_LOGIN_03 | Missing email | Validation |\n"
                    "| TC_LOGIN_04 | Locked account | Negative |"
                ),
                references=(),
            )

        self.assertTrue(decision.answerable)
        self.assertIn("3 case ngoài `Happy Path`", decision.answer)
        self.assertIn("Negative, Validation", decision.answer)
        self.assertEqual(
            decision.sources,
            ("test_cases.md#Test cases",),
        )
        system_instruction = (
            client_factory.return_value.chats.create.call_args.kwargs[
                "config"
            ].system_instruction
        )
        self.assertIn("tổng: 4", system_instruction)
        self.assertIn("ngoài Happy Path: 3", system_instruction)
        chat.send_message.assert_called_once_with(
            "Trong các case trên có bao nhiêu case abnormal?"
        )

    def test_repeated_function_calls_return_unanswerable_instead_of_raising(self):
        function_call = SimpleNamespace(
            name="search_internal_docs",
            args={"query": "profile privacy"},
        )
        function_call_response = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(function_call=function_call)]
                    )
                )
            ]
        )
        reference = ResolvedReference(
            label="Repository",
            name="profile.md",
            content="# Profile\n## Privacy\nProfile rule.",
            source_path="input_document/profile.md",
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat = client_factory.return_value.chats.create.return_value
            chat.send_message.return_value = function_call_response

            decision = generator.answer_question(
                question="Question",
                role="ba",
                role_analysis="# BA",
                references=(reference,),
            )

        self.assertFalse(decision.answerable)
        self.assertEqual(decision.answer, "")
        self.assertEqual(chat.send_message.call_count, 4)

    def test_rejects_malformed_structured_chat_response(self):
        with self.assertRaisesRegex(RuntimeError, "JSON không hợp lệ"):
            _parse_chat_decision("not json")

    def test_requires_answer_for_answerable_response(self):
        payload = json.dumps(
            {"answerable": True, "answer": " ", "sources": []}
        )

        with self.assertRaisesRegex(RuntimeError, "không có nội dung"):
            _parse_chat_decision(payload)

    def test_rejects_source_not_present_in_repository(self):
        response = SimpleNamespace(
            candidates=[],
            text=json.dumps(
                {
                    "answerable": True,
                    "answer": "A grounded-looking answer.",
                    "sources": ["unknown.md#Rules"],
                }
            ),
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            client_factory.return_value.chats.create.return_value.send_message.return_value = (
                response
            )

            with self.assertRaisesRegex(RuntimeError, "không có trong repository"):
                generator.answer_question(
                    question="Question",
                    role="pm",
                    role_analysis="# PM",
                    references=(
                        ResolvedReference(
                            label="Repository",
                            name="known.md",
                            content="# Source\nEvidence.",
                            source_path="input_document/known.md",
                        ),
                    ),
                )

    def test_research_sends_only_the_consented_question(self):
        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            client_factory.return_value.models.generate_content.return_value.text = (
                "Possible solution."
            )

            result = generator.research_question("How should pagination work?")

        self.assertEqual(result, "Possible solution.")
        call = client_factory.return_value.models.generate_content.call_args.kwargs
        self.assertEqual(call["contents"], "How should pagination work?")

    def test_chat_sends_only_the_latest_history_window(self):
        response = SimpleNamespace(
            candidates=[],
            text=json.dumps(
                {
                    "answerable": True,
                    "answer": "Grounded answer.",
                    "sources": ["profile.md#Privacy"],
                }
            ),
        )
        history = [
            (role, f"{role}-{turn}")
            for turn in range(MAX_CHAT_HISTORY_MESSAGES // 2 + 3)
            for role in ("user", "assistant")
        ]
        reference = ResolvedReference(
            label="Repository",
            name="profile.md",
            content="# Profile\n## Privacy\nProfile rule.",
            source_path="input_document/profile.md",
        )

        with (
            patch("scandoc_agent.gemini_client.genai.Client") as client_factory,
            patch("scandoc_agent.gemini_client.reserve_model_request"),
        ):
            generator = GeminiGenerator(
                model_name="gemini-3.5-flash-lite",
                api_key="test-key",
            )
            chat_factory = client_factory.return_value.chats.create
            chat_factory.return_value.send_message.return_value = response
            generator.answer_question(
                question="Follow-up",
                role="ba",
                role_analysis="# BA",
                references=(reference,),
                history=history,
            )

        sent_history = chat_factory.call_args.kwargs["history"]
        self.assertEqual(len(sent_history), MAX_CHAT_HISTORY_MESSAGES)
        self.assertEqual(sent_history[0].parts[0].text, "user-3")


if __name__ == "__main__":
    unittest.main()
