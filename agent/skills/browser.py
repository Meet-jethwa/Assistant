"""
browser.py — Semantic skills for local web portal interactions.
"""

from agent.skills.base import Skill, Step


def build_fetch_page_skill(url: str, output_file: str, regex_pattern: str = ".*") -> Skill:
    """Builds a skill to fetch URL content locally."""
    extract_cmd = (
        f"python3 -c \""
        f"from urllib.request import urlopen; import re; "
        f"html = urlopen('{url}').read().decode('utf-8'); "
        f"match = re.search(r'{regex_pattern}', html, re.I); "
        f"val = match.group(1) if match and match.groups() else (match.group(0) if match else ''); "
        f"open('{output_file}', 'w').write(val)\""
    )

    return Skill(
        name="fetch_page_text",
        description=f"Fetch {url} and extract regex '{regex_pattern}' to {output_file}.",
        steps=[
            Step(
                name="extract_data",
                action_type="launch",
                text_payload=extract_cmd,
                expected_postcondition=f"file_exists:{output_file}",
                default_wait=1.0,
            ),
        ],
        expected_effects=[f"file_exists:{output_file}"],
    )
