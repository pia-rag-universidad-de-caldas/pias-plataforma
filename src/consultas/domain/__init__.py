"""Rules of consultas, without I/O; everything is imported from consultas.domain."""

from .active_config import checked, config_problems, default_config, resolve, usable
from .asker import Asker, Found
from .attachments import budgets, check, kind, merged, piece_length, pieces, spread, vision_model
from .comparer import Comparer
from .comparisons import Asked, compared_question, comparison_batch, panel_properties
from .image_search import ImageSearcher, bridged, checked_image, in_order, similar_to
from .prompt import context, fill, messages, with_attachments
from .records import question_batch, title
from .similar import SimilarFinder
from .similarity import (
    check_document,
    content_scores,
    file_kind,
    guessed_titles,
    normalized,
    outline,
    ranked,
    shared,
    structure,
)
from .targets import targets

__all__ = [
    "Asked",
    "Asker",
    "Comparer",
    "Found",
    "ImageSearcher",
    "SimilarFinder",
    "bridged",
    "budgets",
    "check",
    "check_document",
    "checked",
    "checked_image",
    "compared_question",
    "comparison_batch",
    "config_problems",
    "content_scores",
    "context",
    "default_config",
    "file_kind",
    "fill",
    "guessed_titles",
    "in_order",
    "kind",
    "merged",
    "messages",
    "normalized",
    "outline",
    "panel_properties",
    "piece_length",
    "pieces",
    "question_batch",
    "ranked",
    "resolve",
    "shared",
    "similar_to",
    "spread",
    "structure",
    "targets",
    "title",
    "usable",
    "vision_model",
    "with_attachments",
]
