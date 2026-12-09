"""ScanSlash: local-first academic similarity review."""

__version__ = "0.2.0"

from .engine import ReviewReport, review_document

__all__ = ["ReviewReport", "review_document", "__version__"]
