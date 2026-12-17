"""
stage_00_pull_live_confluence_pages.py

Optional stage 0. Pulls every page and every historical page version from a live
Confluence Cloud space over the REST API and writes them in the same layout as the
synthetic export. Run it, set confluence_source to live (or OKGA_CONFLUENCE_SOURCE=live),
then run stage 3 onward. Glossary pages must hold a table whose header row is
Term, Definition, Synonyms, Steward, Physical columns.

EXPECTED INPUTS
    confluence_live.base_url and space_key in configuration/pipeline_settings.yaml, or
    OKGA_CONFLUENCE_BASE_URL and OKGA_CONFLUENCE_SPACE_KEY
    OKGA_CONFLUENCE_USER_EMAIL and OKGA_CONFLUENCE_API_TOKEN in the environment

EXPECTED OUTPUTS
    domain_runs/<domain>/input_data/source_exports/confluence_live/page_index.json
    domain_runs/<domain>/input_data/source_exports/confluence_live/pages/*.xml

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_00_pull_live_confluence_pages.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from knowledge_graph_library.confluence_rest_connector import ConfluenceRestConnector, pull_space_to_export_folder
from knowledge_graph_library.paths_and_settings import open_domain_run


def main() -> None:
    paths, settings, pack = open_domain_run()
    connector = ConfluenceRestConnector.from_settings(settings)
    counts = pull_space_to_export_folder(connector, settings["confluence_live"]["space_key"], paths.confluence_live_exports)
    print(f"Stage 0 complete ({pack.key}): live Confluence pages pulled")
    print(f"  page versions             {counts['page_versions']}")
    print(f"  steward accounts          {counts['users']}")
    print(f"  written to                {paths.confluence_live_exports.relative_to(paths.root)}")


if __name__ == "__main__":
    main()
