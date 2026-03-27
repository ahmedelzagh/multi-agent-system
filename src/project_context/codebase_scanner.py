"""Codebase scanner - analyzes project structure and conventions

This module scans a project to understand:
- Languages and frameworks used
- Code patterns and conventions
- Recent changes and commits
- Project structure
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, List, Set
import subprocess
from loguru import logger


class CodebaseScanner:
    """Scans a codebase to extract project context"""

    # Language file extensions
    LANGUAGE_EXTENSIONS = {
        "python": {".py"},
        "javascript": {".js", ".jsx"},
        "typescript": {".ts", ".tsx"},
        "java": {".java"},
        "csharp": {".cs"},
        "go": {".go"},
        "rust": {".rs"},
        "cpp": {".cpp", ".cc", ".cxx"},
        "c": {".c"},
    }

    # Framework detection patterns
    FRAMEWORK_PATTERNS = {
        "fastapi": ["fastapi", "from fastapi"],
        "flask": ["flask", "from flask"],
        "django": ["django", "from django"],
        "react": ["react", "from react", "jsx"],
        "vue": ["vue", "from vue"],
        "angular": ["@angular", "angular"],
        "sqlalchemy": ["sqlalchemy", "from sqlalchemy"],
        "pytest": ["pytest", "import pytest"],
    }

    def __init__(self):
        self.project_root = None
        self.cached_context = None

    async def scan(self, project_root: str) -> Dict[str, Any]:
        """
        Scan project and return context

        Args:
            project_root: Root directory of project

        Returns:
            Dictionary with project context
        """
        self.project_root = Path(project_root)

        if not self.project_root.exists():
            logger.warning(f"Project root not found: {project_root}")
            return self._empty_context()

        logger.info(f"Scanning project: {project_root}")

        try:
            context = {
                "project_root": str(self.project_root),
                "languages": self._detect_languages(),
                "frameworks": self._detect_frameworks(),
                "package_managers": self._detect_package_managers(),
                "patterns": self._extract_patterns(),
                "recent_commits": self._get_recent_commits(),
                "file_tree_summary": self._summarize_structure(),
            }

            logger.info(f"Project scan complete: {len(context['languages'])} languages, "
                       f"{len(context['frameworks'])} frameworks")

            return context

        except Exception as e:
            logger.error(f"Error scanning project: {e}")
            return self._empty_context()

    def _detect_languages(self) -> Dict[str, int]:
        """Detect programming languages used in project"""
        languages = {}

        try:
            for root, dirs, files in os.walk(self.project_root):
                # Skip hidden and common non-source directories
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['__pycache__', 'node_modules', 'venv', '.venv']]

                for file in files:
                    ext = Path(file).suffix.lower()

                    for lang, exts in self.LANGUAGE_EXTENSIONS.items():
                        if ext in exts:
                            languages[lang] = languages.get(lang, 0) + 1
                            break

        except Exception as e:
            logger.warning(f"Error detecting languages: {e}")

        return languages

    def _detect_frameworks(self) -> List[str]:
        """Detect frameworks used in project"""
        frameworks = set()

        try:
            # Quick scan of Python requirements
            requirements_files = [
                self.project_root / 'requirements.txt',
                self.project_root / 'poetry.lock',
                self.project_root / 'pipfile',
                self.project_root / 'pyproject.toml',
            ]

            for req_file in requirements_files:
                if req_file.exists():
                    content = req_file.read_text().lower()

                    for framework, patterns in self.FRAMEWORK_PATTERNS.items():
                        if any(pattern in content for pattern in patterns):
                            frameworks.add(framework)

            # Scan package.json for JS frameworks
            package_json = self.project_root / 'package.json'
            if package_json.exists():
                try:
                    package = json.loads(package_json.read_text())
                    deps = {**package.get('dependencies', {}), **package.get('devDependencies', {})}

                    if 'react' in deps:
                        frameworks.add('react')
                    if 'vue' in deps:
                        frameworks.add('vue')
                    if 'angular' in deps:
                        frameworks.add('angular')

                except:
                    pass

        except Exception as e:
            logger.warning(f"Error detecting frameworks: {e}")

        return sorted(list(frameworks))

    def _detect_package_managers(self) -> List[str]:
        """Detect package managers used"""
        managers = []

        files_to_check = {
            'pip': 'requirements.txt',
            'poetry': 'poetry.lock',
            'pipenv': 'Pipfile',
            'npm': 'package.json',
            'yarn': 'yarn.lock',
            'pnpm': 'pnpm-lock.yaml',
            'gradle': 'build.gradle',
            'maven': 'pom.xml',
        }

        for manager, file_name in files_to_check.items():
            if (self.project_root / file_name).exists():
                managers.append(manager)

        return managers

    def _extract_patterns(self) -> Dict[str, Any]:
        """Extract code patterns from project"""
        patterns = {
            "naming_style": "unknown",
            "test_location": "unknown",
            "source_location": "unknown",
        }

        try:
            # Check for src/ vs main / app
            if (self.project_root / 'src').exists():
                patterns["source_location"] = "src/"
            elif (self.project_root / 'app').exists():
                patterns["source_location"] = "app/"
            elif (self.project_root / 'lib').exists():
                patterns["source_location"] = "lib/"

            # Check for tests
            if (self.project_root / 'tests').exists():
                patterns["test_location"] = "tests/"
            elif (self.project_root / 'test').exists():
                patterns["test_location"] = "test/"
            elif (self.project_root / '__tests__').exists():
                patterns["test_location"] = "__tests__/"

        except Exception as e:
            logger.warning(f"Error extracting patterns: {e}")

        return patterns

    def _get_recent_commits(self, limit: int = 10) -> List[Dict]:
        """Get recent commits from git history"""
        try:
            result = subprocess.run(
                ['git', 'log', f'--max-count={limit}', '--oneline'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=5
            )

            if result.returncode == 0:
                commits = []
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        parts = line.split(' ', 1)
                        if len(parts) >= 2:
                            commits.append({
                                "hash": parts[0],
                                "message": parts[1]
                            })
                return commits

        except Exception as e:
            logger.debug(f"Could not get git history: {e}")

        return []

    def _summarize_structure(self, max_depth: int = 2) -> List[str]:
        """Create a summary of directory structure"""
        try:
            structure = []

            for i, (root, dirs, files) in enumerate(os.walk(self.project_root)):
                level = root.replace(str(self.project_root), '').count(os.sep)

                if level > max_depth:
                    continue

                indent = '  ' * level
                rel_path = os.path.relpath(root, self.project_root)

                # Skip hidden and common skip directories
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['__pycache__', 'node_modules', 'venv']]

                if rel_path != '.':
                    structure.append(f"{indent}{os.path.basename(root)}/")

                # List some files in this directory
                visible_files = [f for f in files if not f.startswith('.')][:5]
                for file in visible_files:
                    structure.append(f"{indent}  {file}")

                if len(visible_files) < len(files):
                    structure.append(f"{indent}  ... and {len(files) - len(visible_files)} more files")

        except Exception as e:
            logger.warning(f"Error summarizing structure: {e}")

        return structure

    def _empty_context(self) -> Dict[str, Any]:
        """Return empty context"""
        return {
            "project_root": str(self.project_root) if self.project_root else "unknown",
            "languages": {},
            "frameworks": [],
            "package_managers": [],
            "patterns": {},
            "recent_commits": [],
            "file_tree_summary": [],
        }


__all__ = ["CodebaseScanner"]
