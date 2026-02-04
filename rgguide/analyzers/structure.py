"""Project structure and organization analysis."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from rgguide.analyzers.base import BaseAnalyzer, GuidelineRule


class StructureAnalyzer(BaseAnalyzer):
    """Analyze directory layout and file organization patterns."""

    category = "Project Structure"

    def analyze(self, files: list[Path], **kwargs) -> list[GuidelineRule]:
        repo_path: Path = kwargs.get("repo_path", Path("."))
        rules = []

        # Analyze directory patterns
        dir_patterns: Counter[str] = Counter()
        component_dirs: set[str] = set()
        has_api_src = 0
        has_platform_dirs = 0
        total_components = 0

        seen_components: set[str] = set()

        for f in files:
            try:
                rel = f.relative_to(repo_path)
            except ValueError:
                continue

            parts = rel.parts
            if len(parts) < 2:
                continue

            # Track directory pattern names
            for part in parts[:-1]:
                dir_patterns[part] += 1

            # Detect api/src/mock/unittest pattern per component
            if len(parts) >= 3:
                component = parts[1] if parts[0] in ("rgmanager", "src") else parts[0]
                if component not in seen_components:
                    seen_components.add(component)
                    component_path = repo_path / parts[0] / component if len(parts) > 2 else repo_path / component
                    if component_path.is_dir():
                        total_components += 1
                        subdirs = {d.name for d in component_path.iterdir() if d.is_dir()}
                        if "api" in subdirs and "src" in subdirs:
                            has_api_src += 1
                        if "linux" in subdirs or "win" in subdirs:
                            has_platform_dirs += 1

        # Rule: api/src separation
        if total_components > 0 and has_api_src > 0:
            rules.append(GuidelineRule(
                id="structure-001",
                category=self.category,
                description="Components use api/ (public headers) and src/ (implementation) directory separation",
                confidence=has_api_src / total_components,
                sample_size=total_components,
                details=f"{has_api_src}/{total_components} components follow api/src pattern",
            ))

        # Rule: Platform-specific directories
        if total_components > 0 and has_platform_dirs > 0:
            rules.append(GuidelineRule(
                id="structure-002",
                category=self.category,
                description="Platform-specific code in linux/ and win/ subdirectories",
                confidence=has_platform_dirs / total_components,
                sample_size=total_components,
                details=f"{has_platform_dirs}/{total_components} components have platform dirs",
            ))

        # Rule: Common directory names
        common_dirs = [name for name, count in dir_patterns.most_common(20)
                       if name in ("api", "src", "mock", "unittest", "test", "util")]
        if common_dirs:
            rules.append(GuidelineRule(
                id="structure-003",
                category=self.category,
                description=f"Standard directory convention: {', '.join(common_dirs)}",
                confidence=1.0,
                sample_size=len(files),
                details=f"Directory frequency: {dict(dir_patterns.most_common(15))}",
            ))

        return rules
