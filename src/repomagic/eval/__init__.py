"""Evaluation harness — load suite cases and score MCP path output."""

from repomagic.eval.loader import EvalCase, EvalSuite, load_suite
from repomagic.eval.report import CaseScore, SuiteReport
from repomagic.eval.runner import run_suite

__all__ = [
    "CaseScore",
    "EvalCase",
    "EvalSuite",
    "SuiteReport",
    "load_suite",
    "run_suite",
]
