# Hermes threat-pattern notice

- Source: https://github.com/NousResearch/hermes-agent
- Commit: 67b0134d3d2f0c3a777345899ef6a67793bded9a
- License: MIT (Copyright (c) 2025 Nous Research). The upstream LICENSE file is copied beside this notice.
- Files copied verbatim except for imports: threat_patterns.py, skills_guard.py, skills_guard_credentials.py, LICENSE.
- The only edits are the two import lines in skills_guard.py: `from tools.skills_guard_credentials import ...` and `from tools.threat_patterns import ...` became relative imports. No rule text was changed.
