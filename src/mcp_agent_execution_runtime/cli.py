from __future__ import annotations

import argparse
import json

from .evals import load_cases, run_cases, write_reports
from .sdlc_evals import load_sdlc_cases, run_sdlc_cases, write_sdlc_reports
from .tool_service import DEFAULT_RUNTIME_DIR, RuntimeService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MCP agent execution runtime")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a role-separated agent workflow")
    run_parser.add_argument("request")
    run_parser.add_argument("--session", default="default")
    run_parser.add_argument("--runtime-dir", default=DEFAULT_RUNTIME_DIR)

    context_parser = subparsers.add_parser("context", help="Read bounded context for one session")
    context_parser.add_argument("--session", default="default")
    context_parser.add_argument("--limit", type=int, default=8)
    context_parser.add_argument("--runtime-dir", default=DEFAULT_RUNTIME_DIR)

    eval_parser = subparsers.add_parser("eval", help="Run policy and execution evaluation cases")
    eval_parser.add_argument("--cases", default="evals/runtime_cases.json")
    eval_parser.add_argument("--report-dir", default="reports")

    sdlc_eval_parser = subparsers.add_parser("sdlc-eval", help="Run SDLC review context and test-selection cases")
    sdlc_eval_parser.add_argument("--cases", default="evals/sdlc_review_cases.json")
    sdlc_eval_parser.add_argument("--report-dir", default="reports")

    subparsers.add_parser("mcp", help="Run the official stdio MCP server")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "mcp":
        from .mcp_server import main as run_mcp_server

        run_mcp_server()
        return
    if args.command == "eval":
        summary = run_cases(load_cases(args.cases))
        write_reports(summary, args.report_dir)
        print(json.dumps(summary.to_dict(), indent=2, sort_keys=True))
        raise SystemExit(0 if summary.quality_gate == "pass" else 1)
    if args.command == "sdlc-eval":
        summary = run_sdlc_cases(load_sdlc_cases(args.cases))
        write_sdlc_reports(summary, args.report_dir)
        print(json.dumps(summary.to_dict(), indent=2, sort_keys=True))
        raise SystemExit(0 if summary.quality_gate == "pass" else 1)

    service = RuntimeService(args.runtime_dir)
    if args.command == "run":
        result = service.run_agent_workflow(args.request, args.session)
    else:
        result = service.get_session_context(args.session, args.limit)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
