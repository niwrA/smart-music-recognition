"""Experimental, source-coordinate optical music recognition."""
from .vision import Staff, Candidate, detect_staffs, barline_candidates, filled_head_candidates

from .layout import PageLayout, BoundaryEvidence, analyze_page, section_candidates

from .opening import Opening, SymbolEvidence, HeadEvidence, locate_opening

__all__ = ["Staff", "Candidate", "detect_staffs", "barline_candidates", "filled_head_candidates", "PageLayout", "BoundaryEvidence", "analyze_page", "section_candidates", "Opening", "SymbolEvidence", "HeadEvidence", "locate_opening"]
