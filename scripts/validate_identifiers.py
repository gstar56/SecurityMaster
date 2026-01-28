"""
Manual validation script for identifier normalization.

Usage:
    python scripts/validate_identifiers.py

This script:
1. Loads test payloads from data/identifier_examples.json
2. Attempts to validate each payload using Pydantic
3. Prints results with color-coded PASS/FAIL
"""

import json
import sys
from pathlib import Path

#Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from pydantic import ValidationError
from app.domain.identifiers import Identifier, IdentifierType

#ANSI color codes
class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


def print_header(text: str) -> None:
    """Print a formatted section header."""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'=' * 80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{text}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'=' * 80}{Colors.RESET}\n")


def print_test_pass(text: str) -> None:
    """Print a test success message in green."""
    print(f"{Colors.GREEN}✓ TEST PASS{Colors.RESET} - {text}")


def print_test_fail(text: str) -> None:
    """Print a test failure message in red."""
    print(f"{Colors.RED}✗ TEST FAIL{Colors.RESET} - {text}")

def validate_identifier(payload: dict) -> tuple[bool, str, str]:
    """
    Validate an identifier payload.

    Args:
        payload: Dict with 'id_type' and 'value' keys

    Returns:
        Tuple of (success: bool, message: str, normalized_value: str)
    """
    try:
        identifier = Identifier(
            id_type=IdentifierType(payload["id_type"]),
            value=payload["value"],
        )
        return (
            True,
            f"Normalized to: {identifier.normalized_value}",
            identifier.normalized_value,
        )
    except ValidationError as e:
        #Extract first error message
        first_error = e.errors()[0]
        error_msg = first_error.get("msg", "Unknown error")
        return (False, f"Validation error: {error_msg}", "")
    except KeyError as e:
        return (False, f"Missing required field: {e}", "")
    except Exception as e:
        return (False, f"Unexpected error: {str(e)}", "")
    

def main() -> None:
    """Run validation tests on all examples."""
    print_header("Identifier Validation Test Suite")

    # Load test data
    test_data_path = project_root / "data" / "identifier_examples.json"

    if not test_data_path.exists():
        print(f"{Colors.RED}ERROR:{Colors.RESET} Test data not found at {test_data_path}")
        print(f"Please create data/identifier_examples.json first.")
        sys.exit(1)

    with open(test_data_path) as f:
        data = json.load(f)

    examples = data.get("examples", [])

    if not examples:
        print(f"{Colors.YELLOW}WARNING:{Colors.RESET} No examples found in test data.")
        sys.exit(0)

    print(f"Loaded {len(examples)} test cases from {test_data_path.name}\n")

    # Track results
    tests_passed = 0
    tests_failed = 0

    # Run each test
    for i, example in enumerate(examples, 1):
        name = example.get("name", f"Test {i}")
        payload = example.get("payload", {})
        expected = example.get("expected", "PASS").upper()
        note = example.get("note", "")

        # Validate expected value
        if expected not in ("PASS", "FAIL"):
            print(f"\n{Colors.YELLOW}WARNING:{Colors.RESET} Test {i} has invalid 'expected' value: {expected}")
            expected = "PASS"

        print(f"\n{Colors.BOLD}Test {i}: {name}{Colors.RESET}")
        print(f"  Input: {payload.get('id_type')} = '{payload.get('value')}'")
        if note:
            print(f"  Note: {note}")
        print(f"  Expected: {expected}")

        validation_success, message, normalized = validate_identifier(payload)

        # Check if test result matches expectation
        test_passed = (expected == "PASS" and validation_success) or (expected == "FAIL" and not validation_success)

        if test_passed:
            if expected == "PASS":
                print_test_pass(f"Identifier validated successfully - {message}")
            else:  # expected == "FAIL"
                print_test_pass(f"Identifier correctly rejected - {message}")
            tests_passed += 1
        else:
            if expected == "PASS":
                print_test_fail(f"Expected validation to PASS but got: {message}")
            else:  # expected == "FAIL"
                print_test_fail(f"Expected validation to FAIL but it passed: {message}")
            tests_failed += 1

    # Print summary
    print_header("Test Summary")
    total = len(examples)
    print(f"Total tests: {total}")
    print(f"{Colors.GREEN}Tests passed: {tests_passed}{Colors.RESET}")
    print(f"{Colors.RED}Tests failed: {tests_failed}{Colors.RESET}")
    
    success_rate = (tests_passed / total * 100) if total > 0 else 0
    print(f"Success rate: {success_rate:.1f}%")

    # Exit with appropriate code
    if tests_failed > 0:
        print(f"\n{Colors.RED}❌ {tests_failed} test(s) failed!{Colors.RESET}")
        sys.exit(1)
    else:
        print(f"\n{Colors.GREEN}✅ All {tests_passed} tests passed!{Colors.RESET}")
        sys.exit(0)


if __name__ == "__main__":
    main()