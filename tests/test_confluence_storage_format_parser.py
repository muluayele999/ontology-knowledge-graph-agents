"""
test_confluence_storage_format_parser.py

Unit tests for the Confluence storage format parser: macro namespaces, HTML named
entities, user mentions, code formatted physical columns, and tables that are not glossaries.

EXPECTED INPUTS
    None.

EXPECTED OUTPUTS
    Test results.

HOW TO RUN
    From the repository home:
        python -m pytest tests -q

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

from knowledge_graph_library.confluence_storage_format_parser import extract_glossary_rows, parse_storage_format

PAGE = ('<p>Owner&nbsp;page</p><table><tbody><tr><th>Name</th><th>Value</th></tr><tr><td>x</td><td>y</td></tr></tbody></table>'
        '<table><tbody><tr><th>Term</th><th>Definition</th><th>Synonyms</th><th>Steward</th><th>Physical columns</th></tr>'
        '<tr><td>Subject ID</td><td>Unique identifier&nbsp;of a participant.</td><td>Subject Identifier; SUBJID</td>'
        '<td><ac:link><ri:user ri:account-id="acc-9"/></ac:link></td>'
        '<td><code>DB.S.T.SUBJECT_ID</code><code>DB.S.U.SUBJID</code></td></tr></tbody></table>')


def test_glossary_rows_are_extracted():
    rows = extract_glossary_rows(parse_storage_format(PAGE))
    assert len(rows) == 1
    row = rows[0]
    assert row["term"] == "Subject ID"
    assert row["definition"] == "Unique identifier of a participant."
    assert row["synonyms"] == ["Subject Identifier", "SUBJID"]
    assert row["steward_account_id"] == "acc-9"
    assert row["physical_columns"] == ["DB.S.T.SUBJECT_ID", "DB.S.U.SUBJID"]
