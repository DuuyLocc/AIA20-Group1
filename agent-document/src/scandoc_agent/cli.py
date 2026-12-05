import argparse
import sys

from google import genai
from google.genai import errors, types
from openai import APIStatusError, OpenAI

from .config import (
    DEFAULT_MODEL,
    get_api_key,
    get_base_url,
)
from .gemini_client import translate_llm_api_error
from .markdown_parser import load_markdown_sources
from .prompts import build_qa_instruction


def _run_openai_cli(
    base_url: str,
    api_key: str,
    system_instruction: str,
    single_question: str | None,
    model_name: str,
) -> None:
    client = OpenAI(base_url=base_url, api_key=api_key)
    if single_question:
        try:
            stream = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": single_question},
                ],
                temperature=0.2,
                stream=True,
            )
            print(f"\n[Câu hỏi]: {single_question}\n")
            print("[Agent]: ", end="", flush=True)
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    print(delta, end="", flush=True)
            print("\n")
        except APIStatusError as error:
            translated = translate_llm_api_error(
                error, model_name, provider="openai_stu"
            )
            if translated is not None:
                raise translated from error
            raise
        return

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_instruction}
    ]
    print("=" * 60)
    print(f"[+] Đã nạp tài liệu thành công! Model sử dụng: {model_name}")
    print("[+] Nhập câu hỏi của bạn (gõ 'exit' hoặc 'quit' để thoát).")
    print("=" * 60)
    while True:
        try:
            user_input = input("\nBạn: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nĐã thoát chương trình.")
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "q"}:
            print("Tạm biệt!")
            break

        messages.append({"role": "user", "content": user_input})
        print("\nAgent: ", end="", flush=True)
        try:
            stream = client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.2,
                stream=True,
            )
            assistant_chunks: list[str] = []
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    assistant_chunks.append(delta)
                    print(delta, end="", flush=True)
            print()
            messages.append(
                {"role": "assistant", "content": "".join(assistant_chunks)}
            )
        except APIStatusError as error:
            messages.pop()
            translated = translate_llm_api_error(
                error, model_name, provider="openai_stu"
            )
            if translated is not None:
                print(f"\n[Lỗi]: {translated}")
            else:
                print(f"\n[Lỗi kết nối API]: {error}")
        except Exception as error:
            messages.pop()
            print(f"\n[Lỗi kết nối API]: {error}")


def run_agent(
    doc_path: str,
    single_question: str | None = None,
    model_name: str = DEFAULT_MODEL,
) -> None:
    api_key = get_api_key()
    document_context = load_markdown_sources(doc_path)
    system_instruction = build_qa_instruction(document_context)
    base_url = get_base_url()
    if base_url and api_key.startswith("sk-"):
        _run_openai_cli(
            base_url=base_url,
            api_key=api_key,
            system_instruction=system_instruction,
            single_question=single_question,
            model_name=model_name,
        )
        return

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.2,
    )
    client = genai.Client(api_key=api_key)

    if single_question:
        try:
            response = client.models.generate_content_stream(
                model=model_name,
                contents=single_question,
                config=config,
            )
            print(f"\n[Câu hỏi]: {single_question}\n")
            print("[Agent]: ", end="", flush=True)
            for chunk in response:
                if chunk.text:
                    print(chunk.text, end="", flush=True)
            print("\n")
        except errors.ClientError as error:
            translated = translate_llm_api_error(
                error, model_name, provider="gemini"
            )
            if translated is not None:
                raise translated from error
            raise
        return

    chat = client.chats.create(model=model_name, config=config)
    print("=" * 60)
    print(f"[+] Đã nạp tài liệu thành công! Model sử dụng: {model_name}")
    print("[+] Nhập câu hỏi của bạn (gõ 'exit' hoặc 'quit' để thoát).")
    print("=" * 60)
    while True:
        try:
            user_input = input("\nBạn: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nĐã thoát chương trình.")
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "q"}:
            print("Tạm biệt!")
            break

        print("\nAgent: ", end="", flush=True)
        try:
            for chunk in chat.send_message_stream(user_input):
                if chunk.text:
                    print(chunk.text, end="", flush=True)
            print()
        except errors.ClientError as error:
            translated = translate_llm_api_error(
                error, model_name, provider="gemini"
            )
            if translated is not None:
                print(f"\n[Lỗi]: {translated}")
            else:
                print(f"\n[Lỗi kết nối API]: {error}")
        except Exception as error:
            print(f"\n[Lỗi kết nối API]: {error}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Hỏi đáp trên tài liệu Markdown bằng Gemini API"
    )
    parser.add_argument(
        "-f",
        "--file",
        default="docs/design_auth_01.md",
        help="Đường dẫn tới file .md hoặc thư mục chứa file .md",
    )
    parser.add_argument(
        "-q",
        "--question",
        default=None,
        help="Câu hỏi đơn lẻ; bỏ trống để chat tương tác",
    )
    parser.add_argument(
        "-m",
        "--model",
        default=DEFAULT_MODEL,
        help=f"Tên model Gemini (mặc định: {DEFAULT_MODEL})",
    )
    args = parser.parse_args()
    try:
        run_agent(args.file, args.question, args.model)
    except Exception as error:
        print(f"[Lỗi]: {error}")
        raise SystemExit(1) from error
