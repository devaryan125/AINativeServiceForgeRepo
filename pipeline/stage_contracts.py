"""Stage output contract validation.

Validates that each pipeline stage produces all required outputs
before proceeding to the next stage.
"""
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
import json

@dataclass
class ContractViolation:
    """Represents a missing or invalid stage output."""
    stage: str
    missing_artifact: str
    expected_path: str
    severity: str  # "ERROR" or "WARNING"
    message: Optional[str] = None

class StageContract:
    """Defines required outputs for each pipeline stage."""

    REQUIRED_OUTPUTS = {
        "preflight": {
            "handoff": ["handoffs/preflight-001/report.json"],
            "min_checks_passed": 9
        },
        "ba": {
            "files": ["pipeline/features/feature-{feature_id}.md"],
            "handoff": ["handoffs/ba-001/handoff.json"],
            "git_commit": True
        },
        "design": {
            "files": ["pipeline/planning/{feature_id}/implementation-plan.md"],
            "handoff": ["handoffs/design-001/handoff.json"],
            "git_commit": False  # Optional
        },
        "developer": {
            "files": [],  # Variable - check handoff for file list
            "handoff": ["handoffs/developer-001/handoff.json"],
            "git_commit": True,
            "build_success": True  # Must compile/build
        },
        "tester": {
            "files": [],  # Variable - test files
            "handoff": ["handoffs/tester-001/handoff.json"],
            "verification": [
                "verification/backend-test-output.log",
                "verification/frontend-test-output.log",
                "verification/traceability.md"
            ],
            "tests_pass": True  # All tests must pass
        },
        "reviewer": {
            "files": ["docs/reviews/feature-{feature_id}-review.md"],
            "handoff": ["handoffs/reviewer-001/handoff.json"],
            "verdict_required": True
        },
        "memory": {
            "files": ["pipeline/decisions/feature-{feature_id}-decisions.md"],
            "handoff": ["handoffs/memory-001/handoff.json"],
            "memory_store_update": True,  # memory_pipeline/memory_store.json must be updated
            "git_commit": True
        },
        "delivery": {
            "files": [],  # No files required - this is PR creation + human approval
            "handoff": ["handoffs/delivery-001/handoff.json"],
            "approval_required": True,  # Human must approve/reject/skip
            "git_commit": False  # No code changes in delivery stage
        }
    }

    @classmethod
    def validate(cls, stage: str, run_dir: Path, feature_id: str, repo_root: Optional[Path] = None) -> List[ContractViolation]:
        """
        Validate stage produced all required outputs.

        Args:
            stage: Stage name (ba, developer, tester, etc.)
            run_dir: Path to run directory (pipeline/runs/feature-N-run-001)
            feature_id: Feature identifier (e.g., "feature-5-low-stock-warning")
            repo_root: Repository root path (defaults to current directory)

        Returns:
            List of contract violations (empty if valid)
        """
        violations = []

        if stage not in cls.REQUIRED_OUTPUTS:
            return []  # Unknown stage, skip

        contract = cls.REQUIRED_OUTPUTS[stage]
        repo_root = repo_root or Path.cwd()

        # Check required files
        for file_pattern in contract.get("files", []):
            file_path = repo_root / file_pattern.replace("{feature_id}", feature_id)
            if not file_path.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="file",
                    expected_path=str(file_path),
                    severity="ERROR",
                    message=f"Required file not found"
                ))

        # Check handoff exists
        for handoff_pattern in contract.get("handoff", []):
            handoff_path = run_dir / handoff_pattern
            if not handoff_path.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="handoff",
                    expected_path=str(handoff_path),
                    severity="ERROR",
                    message=f"Handoff JSON not found"
                ))
            else:
                # Validate handoff has required fields
                try:
                    with open(handoff_path) as f:
                        handoff_data = json.load(f)

                    required_fields = ["stage", "feature", "timestamp", "status"]
                    missing_fields = [f for f in required_fields if f not in handoff_data]

                    if missing_fields:
                        violations.append(ContractViolation(
                            stage=stage,
                            missing_artifact="handoff_fields",
                            expected_path=str(handoff_path),
                            severity="WARNING",
                            message=f"Handoff missing fields: {', '.join(missing_fields)}"
                        ))
                except (json.JSONDecodeError, IOError) as e:
                    violations.append(ContractViolation(
                        stage=stage,
                        missing_artifact="handoff_valid",
                        expected_path=str(handoff_path),
                        severity="ERROR",
                        message=f"Invalid handoff JSON: {e}"
                    ))

        # Check verification artifacts (tester stage)
        for verif_pattern in contract.get("verification", []):
            verif_path = run_dir / verif_pattern
            if not verif_path.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="verification",
                    expected_path=str(verif_path),
                    severity="ERROR",
                    message=f"Verification artifact not found"
                ))

        # Check memory store update (memory stage)
        if contract.get("memory_store_update"):
            memory_store = repo_root / "memory_pipeline" / "memory_store.json"
            if not memory_store.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="memory_store",
                    expected_path=str(memory_store),
                    severity="ERROR",
                    message="Memory store file does not exist"
                ))
            else:
                # Validate feature records exist in store
                try:
                    with open(memory_store) as f:
                        store_data = json.load(f)

                    # Check if any records reference this feature
                    # Support multiple naming patterns: "5-low-stock-warning", "feature-5", etc.
                    # Extract feature number (e.g., "5" from "5-low-stock-warning")
                    feature_num = feature_id.split("-")[0] if "-" in feature_id else feature_id
                    feature_short = f"feature-{feature_num}"  # e.g., "feature-5"

                    feature_records = [
                        r for r in store_data.get("records", [])
                        if feature_id in r.get("tags", []) or
                           feature_id in r.get("source", {}).get("feature_id", "") or
                           f"feature-{feature_id}" in r.get("feature", "") or
                           f"feature-{feature_id}" in r.get("source_task", "") or
                           feature_short == r.get("feature") or
                           feature_short == r.get("source_task")
                    ]

                    if not feature_records:
                        violations.append(ContractViolation(
                            stage=stage,
                            missing_artifact="memory_records",
                            expected_path=str(memory_store),
                            severity="WARNING",
                            message=f"No memory records found for {feature_id}"
                        ))
                except (json.JSONDecodeError, IOError) as e:
                    violations.append(ContractViolation(
                        stage=stage,
                        missing_artifact="memory_store_valid",
                        expected_path=str(memory_store),
                        severity="ERROR",
                        message=f"Invalid memory store JSON: {e}"
                    ))

        # Check verdict exists (reviewer stage)
        if contract.get("verdict_required"):
            handoff_path = run_dir / "handoffs" / f"{stage}-001" / "handoff.json"
            if handoff_path.exists():
                try:
                    with open(handoff_path) as f:
                        handoff_data = json.load(f)

                    if "verdict" not in handoff_data:
                        violations.append(ContractViolation(
                            stage=stage,
                            missing_artifact="verdict",
                            expected_path=str(handoff_path),
                            severity="ERROR",
                            message="Reviewer handoff missing verdict field"
                        ))
                except (json.JSONDecodeError, IOError):
                    pass  # Already caught by handoff validation above

        return violations

    @classmethod
    def validate_all_stages(cls, run_dir: Path, feature_id: str, completed_stages: List[str], repo_root: Optional[Path] = None) -> Dict[str, List[ContractViolation]]:
        """
        Validate all completed stages in a run.

        Returns:
            Dict mapping stage name to list of violations
        """
        all_violations = {}

        for stage in completed_stages:
            violations = cls.validate(stage, run_dir, feature_id, repo_root)
            if violations:
                all_violations[stage] = violations

        return all_violations

def validate_stage_completion(stage: str, run_dir: str, feature_id: str, repo_root: Optional[str] = None) -> bool:
    """
    Validate stage completed with all required outputs.

    Args:
        stage: Stage name
        run_dir: Path to run directory
        feature_id: Feature identifier
        repo_root: Repository root (defaults to current directory)

    Returns:
        True if valid, False if contract violated
    """
    run_path = Path(run_dir)
    repo_path = Path(repo_root) if repo_root else Path.cwd()

    violations = StageContract.validate(stage, run_path, feature_id, repo_path)

    if not violations:
        print(f"[OK] Stage '{stage}' contract validated")
        return True

    print(f"[ERROR] Stage '{stage}' contract violations:")
    for v in violations:
        msg = f"   [{v.severity}] Missing {v.missing_artifact}: {v.expected_path}"
        if v.message:
            msg += f"\n      -> {v.message}"
        print(msg)

    # Return False only if there are ERROR-level violations
    has_errors = any(v.severity == "ERROR" for v in violations)
    return not has_errors

def print_contract_summary(run_dir: str, feature_id: str, completed_stages: List[str], repo_root: Optional[str] = None):
    """
    Print a summary of all contract validations.

    Useful for final pre-ship validation.
    """
    run_path = Path(run_dir)
    repo_path = Path(repo_root) if repo_root else Path.cwd()

    print("\n" + "="*60)
    print(f"CONTRACT VALIDATION SUMMARY - {feature_id}")
    print("="*60)

    all_violations = StageContract.validate_all_stages(run_path, feature_id, completed_stages, repo_path)

    if not all_violations:
        print("[OK] All stages passed contract validation")
        return True

    has_errors = False
    for stage, violations in all_violations.items():
        print(f"\n{stage.upper()} stage:")
        for v in violations:
            print(f"  [{v.severity}] {v.missing_artifact}: {v.expected_path}")
            if v.message:
                print(f"      -> {v.message}")
            if v.severity == "ERROR":
                has_errors = True

    print("\n" + "="*60)
    if has_errors:
        print("[ERROR] VALIDATION FAILED - Fix errors before shipping")
        return False
    else:
        print("[WARN] VALIDATION PASSED WITH WARNINGS")
        return True

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 4:
        print("Usage: python stage_contracts.py <stage> <run_dir> <feature_id>")
        print("Example: python stage_contracts.py memory pipeline/runs/feature-5-run-001 feature-5-low-stock-warning")
        sys.exit(1)

    stage = sys.argv[1]
    run_dir = sys.argv[2]
    feature_id = sys.argv[3]

    success = validate_stage_completion(stage, run_dir, feature_id)
    sys.exit(0 if success else 1)
