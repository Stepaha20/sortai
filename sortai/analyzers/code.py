"""Code file analyzer — language detection, project structure hints."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class CodeAnalyzer:
    """Detect programming language, frameworks, and project structure."""

    LANGUAGE_MAP: dict[str, str] = {
        ".py": "Python", ".pyw": "Python", ".pyi": "Python",
        ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
        ".ts": "TypeScript", ".tsx": "TypeScript",
        ".jsx": "React/JSX",
        ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin",
        ".c": "C", ".h": "C/C++ Header",
        ".cpp": "C++", ".cxx": "C++", ".cc": "C++", ".hpp": "C++ Header",
        ".cs": "C#",
        ".go": "Go",
        ".rs": "Rust",
        ".rb": "Ruby",
        ".php": "PHP",
        ".swift": "Swift",
        ".r": "R", ".R": "R",
        ".scala": "Scala",
        ".lua": "Lua",
        ".pl": "Perl", ".pm": "Perl",
        ".sh": "Shell", ".bash": "Bash", ".zsh": "Zsh",
        ".bat": "Batch", ".cmd": "Batch",
        ".ps1": "PowerShell",
        ".sql": "SQL",
        ".html": "HTML", ".htm": "HTML",
        ".css": "CSS", ".scss": "SCSS", ".sass": "SASS", ".less": "LESS",
        ".xml": "XML",
        ".yaml": "YAML", ".yml": "YAML",
        ".toml": "TOML",
        ".json": "JSON",
        ".md": "Markdown", ".rst": "reStructuredText",
        ".dockerfile": "Dockerfile",
        ".makefile": "Makefile",
        ".tf": "Terraform",
        ".proto": "Protocol Buffers",
    }

    FRAMEWORK_INDICATORS: dict[str, list[str]] = {
        "Django": ["django", "models.py", "views.py", "urls.py", "settings.py"],
        "Flask": ["flask", "app.py", "wsgi.py"],
        "FastAPI": ["fastapi", "uvicorn"],
        "React": ["react", "jsx", "tsx", "package.json"],
        "Vue": ["vue", "nuxt"],
        "Angular": ["angular", "@angular"],
        "Express": ["express", "app.js", "server.js"],
        "Spring": ["spring", "springframework"],
        "Rails": ["rails", "Gemfile"],
        "Laravel": ["laravel", "artisan"],
        "Docker": ["Dockerfile", "docker-compose"],
        "Kubernetes": ["kubernetes", "k8s", "deployment.yaml"],
        "pytest": ["pytest", "test_", "conftest.py"],
        "Jest": ["jest", "describe(", "it("],
        "unittest": ["unittest", "TestCase"],
    }

    def analyze(self, path: Path) -> dict[str, Any]:
        """Analyze a code file."""
        result: dict[str, Any] = {
            "metadata": {},
            "summary": "",
            "tags": [],
            "subcategory": "",
        }

        ext = path.suffix.lower()
        language = self.LANGUAGE_MAP.get(ext, "")
        if not language and path.name.lower() in ("dockerfile", "makefile", "vagrantfile"):
            language = path.name.capitalize()

        result["metadata"]["language"] = language
        result["subcategory"] = language

        # Read file content for deeper analysis
        try:
            content = path.read_text(encoding="utf-8", errors="replace")[:30000]
        except Exception:
            content = ""

        if content:
            lines = content.split("\n")
            result["metadata"]["lines"] = len(lines)
            result["metadata"]["non_empty_lines"] = sum(1 for l in lines if l.strip())

            # Detect frameworks
            frameworks = self._detect_frameworks(content, path)
            if frameworks:
                result["metadata"]["frameworks"] = frameworks
                result["tags"].extend(f.lower() for f in frameworks)

            # Detect if it's a test file
            if self._is_test_file(path, content):
                result["tags"].append("test")
                result["subcategory"] = f"{language} Tests"

            # Detect if it's a config file
            if self._is_config_file(path):
                result["tags"].append("config")
                result["subcategory"] = f"{language} Config"

            # Detect shebang
            if content.startswith("#!"):
                shebang = content.split("\n")[0].strip()
                result["metadata"]["shebang"] = shebang

            # Detect imports / dependencies
            imports = self._extract_imports(content, language)
            if imports:
                result["metadata"]["imports"] = imports[:20]

            # Build summary
            parts = [language]
            if frameworks:
                parts.append(", ".join(frameworks[:3]))
            parts.append(f"{result['metadata'].get('lines', 0)} lines")
            result["summary"] = " | ".join(parts)

        else:
            result["summary"] = f"{language} file"

        return result

    def _detect_frameworks(self, content: str, path: Path) -> list[str]:
        """Detect frameworks/libraries used."""
        found: list[str] = []
        content_lower = content.lower()
        name_lower = path.name.lower()

        for framework, indicators in self.FRAMEWORK_INDICATORS.items():
            for indicator in indicators:
                if indicator.lower() in content_lower or indicator.lower() == name_lower:
                    if framework not in found:
                        found.append(framework)
                    break

        return found

    def _is_test_file(self, path: Path, content: str) -> bool:
        """Detect if file is a test file."""
        name = path.name.lower()
        if name.startswith("test_") or name.endswith("_test.py") or name.endswith("_test.js"):
            return True
        if "test" in path.parts:
            return True
        test_patterns = ["def test_", "describe(", "it(", "unittest", "TestCase", "@pytest", "assert("]
        return any(p in content for p in test_patterns)

    def _is_config_file(self, path: Path) -> bool:
        """Detect if file is a configuration file."""
        config_names = {
            "config", "settings", ".env", ".gitignore", ".dockerignore",
            "tsconfig", "jest.config", "webpack.config", "babel.config",
            "pyproject.toml", "setup.cfg", "tox.ini", ".eslintrc",
            ".prettierrc", "Cargo.toml", "go.mod", "package.json",
        }
        name = path.name.lower()
        return name in config_names or name.endswith(".config.js") or name.endswith(".config.ts")

    def _extract_imports(self, content: str, language: str) -> list[str]:
        """Extract top-level imports/dependencies."""
        imports: list[str] = []
        lines = content.split("\n")

        for line in lines[:50]:
            line = line.strip()

            if language in ("Python",):
                if line.startswith("import ") or line.startswith("from "):
                    imports.append(line.split("#")[0].strip())

            elif language in ("JavaScript", "TypeScript", "React/JSX"):
                if line.startswith("import "):
                    imports.append(line.split("//")[0].strip())

            elif language in ("Java", "Kotlin"):
                if line.startswith("import "):
                    imports.append(line.rstrip(";").strip())

            elif language in ("Go",):
                if line.startswith('"') and line.endswith('"'):
                    imports.append(line.strip('"'))

            elif language in ("Rust",):
                if line.startswith("use "):
                    imports.append(line.rstrip(";").strip())

        return imports
