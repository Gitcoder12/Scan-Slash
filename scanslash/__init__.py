"""ScanSlash: local-first academic similarity review."""

__version__ = "0.2.0"

from .engine import ReviewReport, review_document

__all__ = ["ReviewReport", "__version__", "review_document"]
