"""Собирает результаты pytest и после прогона пишет Word-отчёт (python-docx)."""
from report import generate_report

RESULTS = []


def pytest_collection_modifyitems(items):
    for item in items:
        item.user_properties.append(("doc", (item.function.__doc__ or "").strip()))


def pytest_runtest_logreport(report):
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        doc = dict(report.user_properties).get("doc", "")
        RESULTS.append({
            "name": report.nodeid.split("::")[-1],
            "doc": doc,
            "outcome": report.outcome.upper(),
            "duration": report.duration,
        })


def pytest_sessionfinish(session, exitstatus):
    if RESULTS:
        path = generate_report(RESULTS)
        print(f"\nWord-отчёт сохранён: {path}")
