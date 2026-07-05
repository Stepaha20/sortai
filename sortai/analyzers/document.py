"""Document analyzer — PDF/DOCX content extraction, topic detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class DocumentAnalyzer:
    """Extract text content and metadata from document files."""

    SUPPORTED = {".pdf", ".docx", ".doc", ".txt", ".md", ".rtf", ".csv", ".json", ".xml", ".html", ".htm", ".xlsx", ".xls", ".pptx"}

    # Simple keyword-based topic detection
    TOPIC_KEYWORDS: dict[str, list[str]] = {
        "finance": ["invoice", "payment", "budget", "revenue", "profit", "tax", "financial", "accounting", "expense"],
        "legal": ["contract", "agreement", "terms", "liability", "clause", "legal", "court", "lawsuit"],
        "resume": ["resume", "cv", "curriculum", "experience", "education", "skills", "employment", "objective"],
        "academic": ["thesis", "abstract", "research", "hypothesis", "bibliography", "references", "university"],
        "technical": ["api", "documentation", "configuration", "deployment", "architecture", "system", "protocol"],
        "recipe": ["recipe", "ingredients", "instructions", "preheat", "tablespoon", "teaspoon", "cook"],
        "health": ["medical", "health", "diagnosis", "prescription", "patient", "doctor", "symptom"],
        "travel": ["flight", "hotel", "booking", "itinerary", "passport", "reservation", "travel"],
    }

    def analyze(self, path: Path) -> dict[str, Any]:
        """Analyze a document file."""
        result: dict[str, Any] = {
            "metadata": {},
            "summary": "",
            "tags": [],
            "subcategory": "",
        }

        ext = path.suffix.lower()
        if ext not in self.SUPPORTED:
            return result

        # Extract text content based on file type
        text = ""
        try:
            text = self._extract_text(path, ext)
        except Exception:
            pass

        if text:
            # Topic detection
            topic = self._detect_topic(text)
            result["subcategory"] = topic
            result["tags"] = [topic] if topic else []

            # Word count
            words = text.split()
            result["metadata"]["word_count"] = len(words)
            result["metadata"]["char_count"] = len(text)

            # First meaningful line as summary
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            if lines:
                result["summary"] = lines[0][:200]
            else:
                result["summary"] = f"{len(words)} words"

            # Detect language hints (very basic)
            if self._looks_like_spanish(text):
                result["tags"].append("spanish")
            elif self._looks_like_french(text):
                result["tags"].append("french")
            elif self._looks_like_german(text):
                result["tags"].append("german")

        else:
            result["summary"] = f"Document ({ext})"

        return result

    def _extract_text(self, path: Path, ext: str) -> str:
        """Extract plain text from document."""
        if ext in (".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm"):
            return self._read_text_file(path)

        if ext == ".pdf":
            return self._extract_pdf(path)

        if ext == ".docx":
            return self._extract_docx(path)

        if ext in (".xlsx", ".xls"):
            return self._extract_spreadsheet(path)

        if ext == ".pptx":
            return self._extract_pptx(path)

        return ""

    def _read_text_file(self, path: Path) -> str:
        """Read a plain text file."""
        try:
            return path.read_text(encoding="utf-8", errors="replace")[:50000]
        except Exception:
            return ""

    def _extract_pdf(self, path: Path) -> str:
        """Extract text from PDF."""
        try:
            import pdfplumber

            text_parts: list[str] = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages[:50]:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            return "\n".join(text_parts)[:50000]
        except ImportError:
            pass

        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(str(path))
            text_parts = []
            for page in reader.pages[:50]:
                text_parts.append(page.extract_text() or "")
            return "\n".join(text_parts)[:50000]
        except ImportError:
            return ""

    def _extract_docx(self, path: Path) -> str:
        """Extract text from DOCX."""
        try:
            from docx import Document

            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs)[:50000]
        except ImportError:
            return ""

    def _extract_spreadsheet(self, path: Path) -> str:
        """Extract text from spreadsheet."""
        try:
            import openpyxl

            wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
            parts: list[str] = []
            for ws in wb.worksheets[:5]:
                for row in ws.iter_rows(max_row=100, values_only=True):
                    vals = [str(c) for c in row if c is not None]
                    if vals:
                        parts.append(" | ".join(vals))
            wb.close()
            return "\n".join(parts)[:50000]
        except ImportError:
            return ""

    def _extract_pptx(self, path: Path) -> str:
        """Extract text from PPTX."""
        try:
            from pptx import Presentation

            prs = Presentation(str(path))
            parts: list[str] = []
            for slide in prs.slides[:50]:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                parts.append(para.text.strip())
            return "\n".join(parts)[:50000]
        except ImportError:
            return ""

    def _detect_topic(self, text: str) -> str:
        """Detect document topic using keyword matching."""
        text_lower = text.lower()
        scores: dict[str, int] = {}

        for topic, keywords in self.TOPIC_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score >= 2:
                scores[topic] = score

        if scores:
            return max(scores, key=scores.get)  # type: ignore[arg-type]
        return ""

    def _looks_like_spanish(self, text: str) -> bool:
        markers = ["ción", "mente", "que", "por", "para", "está", "también"]
        return sum(1 for m in markers if m in text.lower()) >= 3

    def _looks_like_french(self, text: str) -> bool:
        markers = ["tion", "pour", "dans", "avec", "les", "des", "est", "sont"]
        return sum(1 for m in markers if m in text.lower()) >= 3

    def _looks_like_german(self, text: str) -> bool:
        markers = ["sch", "ung", "ich", "und", "die", "das", "ein", "für"]
        return sum(1 for m in markers if m in text.lower()) >= 3
