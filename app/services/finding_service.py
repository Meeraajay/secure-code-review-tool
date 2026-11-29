
import json
from pathlib import Path


def load_json(report_path: str) -> dict:
    """Load a scanner's JSON report."""
    with open(report_path, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_path(file_path: str, repository_path: str) -> str:
    """Convert an absolute file path into a repository-relative path."""
    try:
        return str(Path(file_path).resolve().relative_to(
            Path(repository_path).resolve()
        )).replace("\\", "/")
    except ValueError:
        return Path(file_path).name


def normalize_bandit_finding(
    finding: dict, repository_path: str
) -> dict:
    """Convert one Bandit finding into the common format."""

    cwe = finding.get("issue_cwe") or {}

    return {
        "scanner": "Bandit",
        "rule_id": finding.get("test_id"),
        "title": finding.get("test_name"),
        "message": finding.get("issue_text"),
        "severity": finding.get("issue_severity", "UNKNOWN").upper(),
        "confidence": finding.get("issue_confidence", "UNKNOWN").upper(),
        "file_path": normalize_path(
            finding.get("filename", ""),
            repository_path
        ),
        "line_number": finding.get("line_number"),
        "cwe": [f"CWE-{cwe['id']}"] if cwe.get("id") else [],
        "code": finding.get("code"),
        "fix": None,
        "references": [finding["more_info"]]
        if finding.get("more_info") else []
    }


def normalize_semgrep_finding(
    finding: dict, repository_path: str
) -> dict:
    """Convert one Semgrep finding into the common format."""

    extra = finding.get("extra") or {}
    metadata = extra.get("metadata") or {}

    severity_map = {
        "ERROR": "HIGH",
        "WARNING": "MEDIUM",
        "INFO": "LOW"
    }

    cwe_data = metadata.get("cwe") or []
    if isinstance(cwe_data, str):
        cwe_data = [cwe_data]

    return {
        "scanner": "Semgrep",
        "rule_id": finding.get("check_id"),
        "title": finding.get("check_id"),
        "message": extra.get("message"),
        "severity": severity_map.get(
            (extra.get("severity") or "UNKNOWN").upper(),
            "UNKNOWN"
        ),
        "confidence": (metadata.get("confidence") or "UNKNOWN").upper(),
        "file_path": normalize_path(
            finding.get("path", ""),
            repository_path
        ),
        "line_number": (finding.get("start") or {}).get("line"),
        "cwe": cwe_data,
        "code": extra.get("lines"),
        "fix": extra.get("fix"),
        "references": [metadata["source"]]
        if metadata.get("source") else []
    }


def remove_duplicate_findings(findings: list[dict]) -> list[dict]:
    """
    Remove exact duplicates from the same scanner.

    Findings from different scanners are kept separately
    for research comparison.
    """

    unique_findings = []
    seen = set()

    for finding in findings:
        key = (
            finding["scanner"],
            finding["file_path"],
            finding["line_number"],
            finding["rule_id"],
            finding["message"]
        )

        if key not in seen:
            seen.add(key)
            unique_findings.append(finding)

    return unique_findings



def calculate_risk_score(finding: dict) -> dict:
    """Calculate a risk score using severity and confidence."""

    score_map = {
        "HIGH": 3,
        "MEDIUM": 2,
        "LOW": 1,
        "UNKNOWN": 0
    }

    severity_score = score_map.get(
        finding.get("severity", "UNKNOWN").upper(), 0
    )

    confidence_score = score_map.get(
        finding.get("confidence", "UNKNOWN").upper(), 0
    )

    risk_score = round(
        (severity_score * 60 + confidence_score * 40) / 3,
        2
    )

    if risk_score >= 80:
        risk_level = "HIGH"
    elif risk_score >= 50:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    finding["risk_score"] = risk_score
    finding["risk_level"] = risk_level

    return finding



def process_findings(
    repository_path: str,
    bandit_report_path: str,
    semgrep_report_path: str
) -> dict:
    """Normalize and deduplicate Bandit and Semgrep findings."""

    bandit_data = load_json(bandit_report_path)
    semgrep_data = load_json(semgrep_report_path)

    findings = []

    for item in bandit_data.get("results", []):
        findings.append(
            normalize_bandit_finding(item, repository_path)
        )

    for item in semgrep_data.get("results", []):
        findings.append(
            normalize_semgrep_finding(item, repository_path)
        )

    original_count = len(findings)

    findings = remove_duplicate_findings(findings)

    findings = [
    calculate_risk_score(finding)
    for finding in findings
]

    output_directory = (
        Path(__file__).resolve().parents[2]
        / "scan_results"
        / Path(repository_path).name
    )
    output_directory.mkdir(parents=True, exist_ok=True)

    output_file = output_directory / "normalized_findings.json"

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(findings, file, indent=4)

    return {
        "message": "Findings normalized and duplicates removed",
        "original_finding_count": original_count,
        "unique_finding_count": len(findings),
        "duplicates_removed": original_count - len(findings),
        "normalized_report": str(output_file)
    }
