"""What goes to the LLM: the previous turns of the chat and, in the last message, the prompt with the numbered chunks
as context. The numbers are the ones the answer cites ([1], [2]...): the order of `sources`."""

import re
from collections.abc import Sequence

from consultas.config import CONTEXT_MARK, QUESTION_MARK, SIMILAR_MIN
from consultas.models import (
    AttachmentKind,
    AttachmentSimilar,
    AttachmentUse,
    DocumentListing,
    DocumentOutline,
    Message,
    Role,
    Source,
    Turn,
)

from .similarity import document_label

_MARKS = re.compile("|".join(re.escape(mark) for mark in (CONTEXT_MARK, QUESTION_MARK)))


def _pages(pages: Sequence[int]) -> str:
    if not pages:
        return ""
    return f"página {pages[0]}" if len(pages) == 1 else f"páginas {', '.join(str(p) for p in pages)}"


def context(sources: Sequence[Source]) -> str:
    """Each chunk with its number, where it comes from and its headings, then its text."""
    blocks = []
    for number, source in enumerate(sources, 1):
        facts = [
            f"Actividad académica: {source.activity}" if source.activity else "",
            source.origin or source.sha256,
            f"PIAA {source.code}" if source.code else "",
            _pages(source.pages),
            " > ".join(source.headings),
        ]
        blocks.append(f"[{number}] {' · '.join(f for f in facts if f)}\n{source.text.strip()}")
    return "\n\n".join(blocks)


def fill(template: str, context_text: str, question: str) -> str:
    """{context} and {question} replaced in one pass: neither the chunks nor the question can bring a mark that gets
    replaced again, and any other brace of the template stays."""
    values = {CONTEXT_MARK: context_text, QUESTION_MARK: question}
    return _MARKS.sub(lambda found: values[found.group(0)], template)


def _similar_lines(similar: AttachmentSimilar) -> list[str]:
    lines = [f"  Documentos oficiales más parecidos a {similar.name} (del más al menos parecido):"]
    for number, document in enumerate(similar.documents, 1):
        facts = [
            document_label(document.name, document.origin, document.sha256),
            f"PIAA {document.code}" if document.code else "",
            document.origin or document.sha256,
            f"parecido {document.scores.combined:.2f} (contenido {document.scores.content:.2f}, "
            f"estructura {document.scores.structure:.2f})",
        ]
        lines.append(f"    {number}. " + " · ".join(f for f in facts if f))
        if document.shared_headings:
            lines.append(f"       títulos en común: {', '.join(document.shared_headings)}")
    best = max((d.scores.combined for d in similar.documents), default=0.0)
    if best < SIMILAR_MIN:
        lines.append(
            f"  Ninguno es realmente parecido a {similar.name} (todos por debajo de {SIMILAR_MIN:.2f}): dígalo así, "
            "son solo los menos lejanos."
        )
    return lines


def shown_text(documents: Sequence[DocumentOutline]) -> str:
    """The answer to a question that only asks to see documents (066) when nothing of them answers more."""
    first = documents[0]
    label = document_label(first.name, first.origin, first.sha256)
    code = f" (PIAA {first.code})" if first.code else ""
    more = f" Hay {len(documents)} versiones; la primera es la más nueva." if len(documents) > 1 else ""
    return f"Aquí está {label}{code}.{more} Pregúnteme lo que quiera saber de él."


def listing_text(listing: DocumentListing) -> str:
    """The answer to a question that asks for every document that follows something (feature 066): exact, from data,
    without the LLM (a model would get the count and the names wrong)."""
    if not listing.total:
        return f"No encontré documentos con {listing.criteria}."
    shown = len(listing.documents)
    head = f"Encontré {listing.total} documento{'' if listing.total == 1 else 's'} con {listing.criteria}"
    head += "." if shown == listing.total else f"; estos son los primeros {shown}."
    lines = [
        f"{number}. {document_label(d.name, d.origin, d.sha256)}"
        + (f" · PIAA {d.code}" if d.code else "")
        + f" · {d.detail}"
        for number, d in enumerate(listing.documents, 1)
    ]
    return head + "\n\n" + "\n".join(lines)


def with_attachments(
    question: str,
    uses: Sequence[AttachmentUse],
    similar: Sequence[AttachmentSimilar] = (),
    documents: Sequence[DocumentOutline] = (),
) -> str:
    """The question and, if it brought attachments, what they are: their names, of an image what the vision model
    saw in it (so that a model without vision knows it too) and, of each one, the official documents most like it
    by content and structure (feature 065: the context's chunks come from them)."""
    if documents:  # the question named them (feature 066): the context comes from them
        lines = ["Documentos que nombra la pregunta (el contexto viene de ellos; se le muestran a quien pregunta):"]
        for document in documents:
            label = document_label(document.name, document.origin, document.sha256)
            lines.append(f"- {label}" + (f" · PIAA {document.code}" if document.code else "") + f" · {document.origin}")
        for found in similar:
            lines += _similar_lines(found)
        question = f"{question}\n\n" + "\n".join(lines)
    if not uses:
        return question
    closest = {s.name: s for s in similar}
    lines = []
    for use in uses:
        if use.kind is AttachmentKind.IMAGE and use.description:
            lines.append(f"- {use.name} (imagen): {use.description}")
        else:
            lines.append(f"- {use.name} ({use.kind.value}): sus fragmentos buscaron los parecidos del contexto")
        if use.name in closest:
            lines += _similar_lines(closest[use.name])
    return f"{question}\n\nAdjuntos:\n" + "\n".join(lines)


def messages(
    template: str,
    history: Sequence[Turn],
    sources: Sequence[Source],
    question: str,
    images: Sequence[str] = (),
) -> list[Message]:
    """The previous turns as they were asked and answered, and the prompt as the last message (with the images, for
    a model that sees them)."""
    found: list[Message] = []
    for turn in history:
        found += [Message(Role.USER, turn.question), Message(Role.ASSISTANT, turn.answer)]
    found.append(Message(Role.USER, fill(template, context(sources), question), tuple(images)))
    return found
