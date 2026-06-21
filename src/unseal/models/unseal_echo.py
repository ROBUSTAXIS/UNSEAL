import json
import typer
from typing import Any, NoReturn
from .enums import UnsealRunStatus


def echo_json(data: dict[str, Any]) -> None:
    """データをJSON形式で出力する。"""
    typer.echo(json.dumps(data, indent=4, ensure_ascii=False))


def echo_error_report_at_run(
    step_name: str, error_message: str, summary: str, next_action: str
) -> NoReturn:

    report = {
        "step": step_name,
        "status": UnsealRunStatus.ERROR,
        "error": error_message,
        "summary": summary,
        "next_action": next_action,
    }

    echo_json(report)

    raise typer.Exit(2)


def echo_error_report(error_message: str, summary: str, next_action: str) -> NoReturn:

    report = {
        "status": UnsealRunStatus.ERROR,
        "error": error_message,
        "summary": summary,
        "next_action": next_action,
    }

    echo_json(report)

    raise typer.Exit(2)


def echo_except_report_at_run(step_name: str, e: Exception, summary: str) -> NoReturn:
    report = {
        "step": step_name,
        "status": UnsealRunStatus.ERROR,
        "error": str(e),
        "summary": summary,
    }

    echo_json(report)

    raise typer.Exit(1)


def echo_except_report(e: Exception, summary: str) -> NoReturn:
    report = {
        "status": UnsealRunStatus.ERROR,
        "error": str(e),
        "summary": summary,
    }

    echo_json(report)

    raise typer.Exit(1)


def echo_system_error_report(error_message: str, summary: str) -> NoReturn:
    report = {
        "status": UnsealRunStatus.ERROR,
        "error": error_message,
        "summary": summary,
    }

    echo_json(report)

    raise typer.Exit(1)
