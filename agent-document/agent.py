"""Backward-compatible command-line entry point for ScanDocAgent."""

import sys
from collections.abc import Sequence
from pathlib import Path
from dotenv import load_dotenv
from google import genai

from scandoc_agent.cli import main, run_agent
from scandoc_agent.config import DEFAULT_MODEL
from scandoc_agent.markdown_parser import load_markdown_sources
from scandoc_agent.prompts import build_qa_instruction as build_system_instruction

__all__ = [
    "DEFAULT_MODEL",
    "build_system_instruction",
    "genai",
    "load_markdown_sources",
    "load_dotenv",
    "main",
    "run_agent",
    "sys",
]


if __name__ == "__main__":
    main()
