"""
test_splits.py - Test dataset splits and verify zero cross-split leakage.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLITS_DIR = ROOT / "data" / "splits"


def test_splits_exist_and_disjoint():
    train_file = SPLITS_DIR / "train.json"
    val_file   = SPLITS_DIR / "val.json"
    test_file  = SPLITS_DIR / "test.json"

    assert train_file.exists(), "train.json split missing"
    assert val_file.exists(),   "val.json split missing"
    assert test_file.exists(),  "test.json split missing"

    with open(train_file, "r", encoding="utf-8") as f:
        train_data = json.load(f)
    with open(val_file, "r", encoding="utf-8") as f:
        val_data = json.load(f)
    with open(test_file, "r", encoding="utf-8") as f:
        test_data = json.load(f)

    train_ids = {item["sample_id"] for item in train_data}
    val_ids   = {item["sample_id"] for item in val_data}
    test_ids  = {item["sample_id"] for item in test_data}

    # Ensure all splits are non-empty
    assert len(train_ids) > 0
    assert len(val_ids) > 0
    assert len(test_ids) > 0

    # Leakage assertion: intersections must be empty
    assert len(train_ids.intersection(val_ids)) == 0, "Leakage detected between train and val!"
    assert len(train_ids.intersection(test_ids)) == 0, "Leakage detected between train and test!"
    assert len(val_ids.intersection(test_ids)) == 0, "Leakage detected between val and test!"

    # Session-level leakage check: no session shared between splits
    train_sessions = {item["session_id"] for item in train_data}
    val_sessions   = {item["session_id"] for item in val_data}
    test_sessions  = {item["session_id"] for item in test_data}

    assert len(train_sessions.intersection(val_sessions)) == 0, "Session leakage between train and val!"
    assert len(train_sessions.intersection(test_sessions)) == 0, "Session leakage between train and test!"
    assert len(val_sessions.intersection(test_sessions)) == 0, "Session leakage between val and test!"

    # Ensure synthetic flag is set on all items
    for item in train_data + val_data + test_data:
        assert item.get("synthetic") is True
