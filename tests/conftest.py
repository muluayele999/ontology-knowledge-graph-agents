"""
conftest.py

Puts the repository home on the import path so tests import knowledge_graph_library and
the Lambda handler the same way the stage scripts do.

Author: Mulu Ayele, PhD - Statistical Genetics/Genomics; MSc Computer Science, AI/ML track
"""

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "aws_infrastructure" / "grounded_agent_lambda"))
