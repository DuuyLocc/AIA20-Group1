from collections.abc import Sequence
from typing import Protocol

from .context_resolver import ContextResolution
from .context_resolver import ResolvedReference
from .markdown_parser import ParsedDocument
from .output import OUTPUT_FILENAMES, render_output


class RoleGenerator(Protocol):
    def generate(
        self,
        role: str,
        document: ParsedDocument,
        references: tuple[ResolvedReference, ...],
    ) -> str: ...


def analyze_document(
    document: ParsedDocument,
    context: ContextResolution,
    roles: Sequence[str],
    generator: RoleGenerator,
) -> dict[str, str]:
    if not roles:
        raise ValueError("Hãy chọn ít nhất một vai trò Developer hoặc Tester.")

    outputs: dict[str, str] = {}
    for role in roles:
        if role not in OUTPUT_FILENAMES:
            raise ValueError(f"Vai trò không được hỗ trợ: {role}")
        generated_content = generator.generate(role, document, context.references)
        outputs[role] = render_output(
            role=role,
            source_name=document.source_name,
            content=generated_content,
            references=context.references,
            missing_targets=context.missing_targets,
        )
    return outputs
