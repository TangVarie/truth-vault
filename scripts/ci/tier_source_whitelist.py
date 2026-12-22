# Regression: tier_extraction.source previously fell back to "状态字段"
# via .get(default) on any unknown value, silently dropping tier for
# C-family projects whose source is "备注字段". Now validated up-front.
import tempfile, os
from pathlib import Path
import yaml
import _common

with tempfile.TemporaryDirectory() as td:
    td_path = Path(td)
    _common._MAPPINGS_DIR = td_path

    def write(name, body):
        (td_path / f"{name}.yaml").write_text(
            yaml.safe_dump(body, allow_unicode=True), encoding="utf-8"
        )

    # 1. valid source 状态字段
    write("p1", {
        "project_id": "p1",
        "field_mapping": {"a": "raw_content"},
        "tier_extraction": {"source": "状态字段", "rules": []},
    })
    assert _common.load_mapping("p1")["project_id"] == "p1"
    print("  ✓ source=状态字段 accepted")

    # 2. valid source 备注字段
    write("p2", {
        "project_id": "p2",
        "field_mapping": {"a": "raw_content"},
        "tier_extraction": {"source": "备注字段", "rules": []},
    })
    _common.load_mapping("p2")
    print("  ✓ source=备注字段 accepted")

    # 3. typo rejected with helpful message
    write("p3", {
        "project_id": "p3",
        "field_mapping": {"a": "raw_content"},
        "tier_extraction": {"source": "状态字"},
    })
    try:
        _common.load_mapping("p3")
        raise AssertionError("typo should have been rejected")
    except ValueError as e:
        assert "tier_extraction.source" in str(e), e
        print("  ✓ source=状态字 (typo) rejected with helpful message")

    # 4. absent source → no validation (legacy mappings still load)
    write("p4", {
        "project_id": "p4",
        "field_mapping": {"a": "raw_content"},
    })
    _common.load_mapping("p4")
    print("  ✓ absent source ignored (legacy mappings still load)")

    # 5. tier_extraction without source key → no validation
    write("p5", {
        "project_id": "p5",
        "field_mapping": {"a": "raw_content"},
        "tier_extraction": {"rules": []},
    })
    _common.load_mapping("p5")
    print("  ✓ tier_extraction without source key still loads")

print("\ntier_source whitelist: all 5 checks passed")
