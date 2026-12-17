"""
stage_03_map_sources_to_named_graphs.py

Stage 3. Parses the Confluence pages (synthetic or live, per confluence_source in the
settings), then runs every mapping specification in the domain's mapping folder to produce
one named graph per source system plus a provenance graph.

EXPECTED INPUTS
    domain_runs/<domain>/input_data/source_exports/** (stage 1, or stage 0 for live Confluence)
    mappings/<domain mapping folder>/*.yaml
    Optional --domain pharma | insurance | lending

EXPECTED OUTPUTS
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/pages.json
    domain_runs/<domain>/generated_outputs/stage_03_mapping/parsed_confluence/glossary_rows.json
    domain_runs/<domain>/generated_outputs/stage_03_mapping/source_named_graphs.nq
    domain_runs/<domain>/generated_outputs/stage_03_mapping/mapping_summary.json

HOW TO RUN
    From the repository home:
        python pipeline_stages/stage_03_map_sources_to_named_graphs.py --domain insurance

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rdflib import Dataset

from knowledge_graph_library.confluence_storage_format_parser import parse_confluence_export
from knowledge_graph_library.declarative_mapping_engine import DeclarativeMappingEngine
from knowledge_graph_library.paths_and_settings import confluence_export_folder, open_domain_run


def main() -> None:
    paths, settings, pack = open_domain_run()
    output = paths.output_folder("stage_03_mapping")
    parse_counts = parse_confluence_export(confluence_export_folder(paths, settings), output / "parsed_confluence")

    dataset = Dataset()
    engine = DeclarativeMappingEngine(paths.workspace)
    mapping_folder = paths.domain_mappings_folder(pack)
    results = [engine.run_mapping_file(mapping_folder / name, dataset) for name in pack.mapping_order]
    dataset.serialize(destination=str(output / "source_named_graphs.nq"), format="nquads")

    summary = {"domain": pack.key, "confluence_source": settings["confluence_source"], "confluence_parse": parse_counts,
               "mappings": results, "total_quads": sum(len(g) for g in dataset.graphs())}
    (output / "mapping_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Stage 3 complete ({pack.key}): sources mapped to named graphs")
    print(f"  confluence pages parsed   {parse_counts['pages']} ({settings['confluence_source']})")
    print(f"  glossary rows parsed      {parse_counts['glossary_rows']}")
    for result in results:
        print(f"  {result['mapping_file']:40s} records {result['records']:5d}  triples {result['triples_added']:6d}")
    print(f"  total quads               {summary['total_quads']}")


if __name__ == "__main__":
    main()
