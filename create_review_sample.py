
import json
import csv
import random
from pathlib import Path

random.seed(42)

input_file = Path("scan_results/requests/normalized_findings.json")
output_file = Path("manual_review_pilot_30.csv")

with open(input_file, "r", encoding="utf-8") as file:
    data = json.load(file)

findings = data if isinstance(data, list) else data.get("findings", [])

# Include every HIGH-risk finding
high_risk = [
    item for item in findings
    if item.get("risk_level") == "HIGH"
]

if len(high_risk) > 30:
    raise ValueError("More than 30 HIGH-risk findings. Adjust the sample size.")

remaining = [
    item for item in findings
    if item not in high_risk
]

# Ensure at least 5 Semgrep findings overall
high_semgrep = sum(
    1 for item in high_risk
    if item.get("scanner") == "Semgrep"
)

semgrep_needed = max(0, 5 - high_semgrep)
semgrep_pool = [
    item for item in remaining
    if item.get("scanner") == "Semgrep"
]

bandit_pool = [
    item for item in remaining
    if item.get("scanner") == "Bandit"
]

semgrep_count = min(semgrep_needed, len(semgrep_pool))
bandit_count = 30 - len(high_risk) - semgrep_count

if bandit_count > len(bandit_pool):
    raise ValueError("Not enough Bandit findings for this sample.")

selected = (
    high_risk
    + random.sample(semgrep_pool, semgrep_count)
    + random.sample(bandit_pool, bandit_count)
)

random.shuffle(selected)

fields = [
    "sample_id", "scanner", "rule_id", "title",
    "severity", "confidence", "risk_score", "risk_level",
    "file_path", "line_number", "message", "code",
    "manual_label", "reviewer_notes"
]

with open(output_file, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()

    for index, finding in enumerate(selected, start=1):
        row = {key: finding.get(key, "") for key in fields}
        row["sample_id"] = index
        row["manual_label"] = ""
        row["reviewer_notes"] = ""
        writer.writerow(row)

print("Pilot dataset created successfully!")
print("Total findings:", len(selected))
print("Bandit:", sum(x["scanner"] == "Bandit" for x in selected))
print("Semgrep:", sum(x["scanner"] == "Semgrep" for x in selected))
print("HIGH risk:", sum(x["risk_level"] == "HIGH" for x in selected))
print("Saved to:", output_file)
