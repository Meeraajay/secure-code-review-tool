
import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models import Scan, Finding

from app.services.git_service import (
    validate_github_url,
    clone_repository,
    find_python_files
)

from app.services.scanner_service import run_all_scanners
from app.services.finding_service import process_findings


router = APIRouter(prefix="/scans", tags=["Scans"])


class ScanRequest(BaseModel):
    repository_url: HttpUrl


@router.post("/")
def create_scan(request: ScanRequest):

    repository_url = str(request.repository_url)
    db = SessionLocal()

    try:
        # Step 1: Validate GitHub URL
        if not validate_github_url(repository_url):
            raise HTTPException(
                status_code=400,
                detail="Invalid GitHub repository URL"
            )

        # Step 2: Clone repository
        repository_path = clone_repository(repository_url)

        # Step 3: Find Python files
        python_files = find_python_files(repository_path)

        if not python_files:
            raise HTTPException(
                status_code=400,
                detail="No Python files found in this repository"
            )

        # Step 4: Run Bandit and Semgrep
        scan_results = run_all_scanners(
            repository_path,
            python_files
        )

        # Step 5: Normalize, remove duplicates and calculate risk scores
        processing_results = process_findings(
            repository_path,
            scan_results["reports"]["bandit"],
            scan_results["reports"]["semgrep"]
        )

        # Step 6: Load normalized findings
        with open(
            processing_results["normalized_report"],
            "r",
            encoding="utf-8"
        ) as file:
            findings_data = json.load(file)

        # Step 7: Create scan record
        scan = Scan(
            repository_url=repository_url,
            status="completed",
            python_file_count=len(python_files)
        )

        db.add(scan)
        db.flush()

        # Step 8: Store findings linked to this scan
        for item in findings_data:

            finding = Finding(
                scan_id=scan.id,
                scanner=item.get("scanner"),
                rule_id=item.get("rule_id"),
                title=item.get("title"),
                message=item.get("message"),
                severity=item.get("severity"),
                confidence=item.get("confidence"),
                file_path=item.get("file_path"),
                line_number=item.get("line_number"),
                cwe=item.get("cwe"),
                code=item.get("code"),
                fix=item.get("fix"),
                references=item.get("references"),
                risk_score=item.get("risk_score"),
                risk_level=item.get("risk_level")
            )

            db.add(finding)

        # Step 9: Commit everything to PostgreSQL
        db.commit()

        return {
            "message": "Repository scanned and findings stored successfully",
            "scan_id": scan.id,
            "repository_url": repository_url,
            "python_file_count": len(python_files),
            "original_finding_count": processing_results[
                "original_finding_count"
            ],
            "unique_finding_count": processing_results[
                "unique_finding_count"
            ],
            "duplicates_removed": processing_results[
                "duplicates_removed"
            ],
            "stored_findings": len(findings_data)
        }

    except HTTPException:
        db.rollback()
        raise

    except FileExistsError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Repository already exists locally. Remove the existing clone before scanning again."
        )

    except (RuntimeError, SQLAlchemyError, Exception) as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )

    finally:
        db.close()
