from check_plan_conformance import evaluate_code, referenced_dirs
from check_test_integrity import evaluate, is_test_file
from sdlc_common import missing_sections, path_matches, planned_paths

PLAN = """# Plan: claims status next step (spec.md, intent #12)

## Files that change
- `src/ClaimsStatus.Api/Claims/ClaimStatusEndpoints.cs` (modified) add next step
- src/ClaimsStatus.Api/Claims/NextStep.cs (new)
- `tests/ClaimsStatus.Tests/*ApiTests.cs` (modified)
- `src/ClaimsStatus.Api/wwwroot/` page shows the new fields

## Order of work
1. Endpoint

## Risks
None

## Proof
Tests
"""


def test_planned_paths_reads_backticked_bare_glob_and_directory_entries():
    assert planned_paths(PLAN) == [
        "src/ClaimsStatus.Api/Claims/ClaimStatusEndpoints.cs",
        "src/ClaimsStatus.Api/Claims/NextStep.cs",
        "tests/ClaimsStatus.Tests/*ApiTests.cs",
        "src/ClaimsStatus.Api/wwwroot/",
    ]


def test_path_matching_supports_globs_and_directories():
    assert path_matches("tests/ClaimsStatus.Tests/ClaimStatusApiTests.cs", "tests/ClaimsStatus.Tests/*ApiTests.cs")
    assert path_matches("src/ClaimsStatus.Api/wwwroot/app.js", "src/ClaimsStatus.Api/wwwroot/")
    assert not path_matches("src/ClaimsStatus.Api/Program.cs", "src/ClaimsStatus.Api/Claims/NextStep.cs")


def test_unplanned_code_fails_unless_plan_is_updated():
    changed = ["src/ClaimsStatus.Api/Claims/NextStep.cs", "src/ClaimsStatus.Api/Program.cs"]
    unplanned, _, errors = evaluate_code(changed, {"12-next-step": PLAN}, plan_updated=False)
    assert unplanned == ["src/ClaimsStatus.Api/Program.cs"]
    assert errors

    _, _, errors = evaluate_code(changed, {"12-next-step": PLAN}, plan_updated=True)
    assert not errors


def test_plan_is_found_through_the_build_task_issue():
    task_body = "Implement `docs/changes/12-next-step/plan.md` exactly."
    assert referenced_dirs([task_body], [], []) == ["12-next-step"]
    assert referenced_dirs([], [12], ["7-other", "12-next-step"]) == ["12-next-step"]


def test_missing_sections_ignores_template_comments():
    assert missing_sections("## Problem\n<!-- write here -->\n## Proposed outcome\nBetter\n",
                            ("Problem", "Proposed outcome")) == ["Problem"]


def test_test_integrity_blocks_removed_and_skipped_tests():
    before = "[Fact]\npublic void A() { Assert.True(true); }\n[Fact]\npublic void B() { Assert.True(true); }\n"
    removed = "[Fact]\npublic void A() { Assert.True(true); }\n"
    skipped = '[Fact(Skip = "flaky")]\npublic void A() { }\n[Fact]\npublic void B() { Assert.True(true); }\n'
    path = "tests/ClaimsStatus.Tests/ClaimStatusApiTests.cs"

    assert is_test_file(path)
    assert [f.severity for f in evaluate([("M", path, before, removed)])] == ["error"]
    assert "error" in [f.severity for f in evaluate([("M", path, before, skipped)])]
    assert [f.message for f in evaluate([("D", path, before, None)])] == ["test file deleted (2 tests)"]
    assert evaluate([("M", "src/ClaimsStatus.Api/Program.cs", "a", "b")]) == []


def test_test_integrity_allows_adding_tests():
    before = "[Fact]\npublic void A() { Assert.True(true); }\n"
    after = before + "[Theory]\n[InlineData(1)]\npublic void B(int x) { Assert.Equal(1, x); }\n"
    assert evaluate([("M", "tests/X/YTests.cs", before, after)]) == []
