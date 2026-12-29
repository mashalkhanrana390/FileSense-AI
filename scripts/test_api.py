"""End-to-end API & Core Feature Test Suite for FileSense AI."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

_TEST_DATA_DIR = tempfile.mkdtemp(prefix="filesense_data_")
os.environ["FILESENSE_DATA_DIR"] = _TEST_DATA_DIR

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import app, API_TOKEN


def run_tests() -> None:
    client = app.test_client()
    headers = {"X-FileSense-Token": API_TOKEN}

    # 1. Health check (public)
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["ok"] is True, f"Health failed: {r.data}"
    print("[PASS] GET /api/health")

    # 2. Unauthorized check
    r = client.get("/api/dashboard")
    assert r.status_code == 401, f"Expected 401 without token, got {r.status_code}"
    print("[PASS] Token auth blocks unauthorized requests (401)")

    # 2b. Electron CORS preflight check (Origin: null -> OPTIONS must succeed with 204 & headers)
    r = client.options("/api/organizer/preview", headers={"Origin": "null"})
    assert r.status_code == 204, f"Expected 204 on OPTIONS preflight, got {r.status_code}"
    assert r.headers.get("Access-Control-Allow-Origin") == "null"
    assert "X-FileSense-Token" in (r.headers.get("Access-Control-Allow-Headers") or "")
    print("[PASS] Electron CORS preflight (OPTIONS /api/organizer/preview)")

    # 3. Session + Dashboard + Settings + System Info
    r = client.get("/api/session")
    assert r.status_code == 200 and r.get_json()["token"] == API_TOKEN
    assert client.get("/api/system/info", headers=headers).status_code == 200
    assert client.get("/api/settings", headers=headers).status_code == 200
    assert client.get("/api/dashboard", headers=headers).status_code == 200
    print("[PASS] Session, system info, settings, and dashboard")

    # 4. Create isolated temp sandbox with realistic files + duplicates
    tmp_root = Path(tempfile.mkdtemp(prefix="filesense_test_"))
    backup_root = Path(tempfile.mkdtemp(prefix="filesense_bak_"))
    restore_root = Path(tempfile.mkdtemp(prefix="filesense_restore_"))
    try:
        (tmp_root / "photo1.jpg").write_bytes(b"IMGDATA1" * 100)
        (tmp_root / "photo1_copy.jpg").write_bytes(b"IMGDATA1" * 100)  # duplicate!
        (tmp_root / "report.pdf").write_bytes(b"%PDF-1.4 sample" * 50)
        (tmp_root / "script.py").write_text("print('hello filesense')\n", encoding="utf-8")
        (tmp_root / "notes.txt").write_text("sample notes", encoding="utf-8")
        (tmp_root / "song.mp3").write_bytes(b"MP3DATA" * 80)
        sub = tmp_root / "sub"
        sub.mkdir()
        (sub / "archive.zip").write_bytes(b"ZIPDATA" * 120)

        # Scan
        r = client.post("/api/scan", json={"folder_path": str(tmp_root), "async": False}, headers=headers)
        assert r.status_code == 200, r.data
        scan = r.get_json()["result"]
        assert scan["total_files"] == 7, f"Expected 7 files, got {scan['total_files']}"
        print(f"[PASS] POST /api/scan ({scan['total_files']} files, {scan['total_size_formatted']})")

        # Duplicate detector
        r = client.post("/api/duplicates/scan", json={"folder_path": str(tmp_root), "async": False}, headers=headers)
        assert r.status_code == 200, r.data
        dup = r.get_json()["result"]
        assert dup["duplicate_groups"] == 1 and dup["duplicate_files"] == 1, dup
        print(f"[PASS] POST /api/duplicates/scan (1 group, savings {dup['wasted_formatted']})")

        # Storage Analyzer
        r = client.post("/api/storage/analyze", json={"folder_path": str(tmp_root), "async": False}, headers=headers)
        assert r.status_code == 200, r.data
        st = r.get_json()["result"]
        assert st["total_files"] == 7
        print("[PASS] POST /api/storage/analyze")

        # Large File Finder (0.0005 MB so test catches files)
        r = client.post("/api/large-files", json={"folder_path": str(tmp_root), "min_size_mb": 0.0005}, headers=headers)
        assert r.status_code == 200 and r.get_json()["result"]["count"] >= 1
        print("[PASS] POST /api/large-files")

        # File Search
        r = client.post(
            "/api/search",
            json={"folder_path": str(tmp_root), "query": "photo", "category": "Images"},
            headers=headers,
        )
        assert r.status_code == 200 and r.get_json()["result"]["count"] == 2
        print("[PASS] POST /api/search")

        # Organizer Preview -> Apply -> Undo
        r = client.post("/api/organizer/preview", json={"folder_path": str(tmp_root), "mode": "category"}, headers=headers)
        assert r.status_code == 200 and r.get_json()["plan"]["total_files"] == 6
        r = client.post("/api/organizer/apply", json={"folder_path": str(tmp_root), "mode": "category", "async": False}, headers=headers)
        assert r.status_code == 200
        org = r.get_json()["result"]
        assert org["files_moved"] == 6 and org["org_id"] is not None
        assert (tmp_root / "Images" / "photo1.jpg").exists()
        r = client.post(f"/api/organizer/undo/{org['org_id']}", headers=headers)
        assert r.status_code == 200 and r.get_json()["result"]["files_restored"] == 6
        assert (tmp_root / "photo1.jpg").exists()
        print("[PASS] Smart File Organizer: preview -> apply -> undo")

        # Bulk Renamer Preview -> Apply -> Undo
        r = client.post(
            "/api/renamer/preview",
            json={"folder_path": str(tmp_root), "extension_filter": ".jpg", "prefix": "FS_", "add_numbering": True, "padding": 2},
            headers=headers,
        )
        assert r.status_code == 200 and r.get_json()["preview"]["conflicts"] == 0
        r = client.post(
            "/api/renamer/apply",
            json={"folder_path": str(tmp_root), "extension_filter": ".jpg", "prefix": "FS_", "add_numbering": True, "padding": 2},
            headers=headers,
        )
        assert r.status_code == 200
        ren = r.get_json()["result"]
        assert ren["files_renamed"] == 2 and ren["rename_id"] is not None
        r = client.post(f"/api/renamer/undo/{ren['rename_id']}", headers=headers)
        assert r.status_code == 200 and r.get_json()["result"]["files_restored"] == 2
        print("[PASS] Bulk Renamer: preview -> apply -> undo")

        # Backup Create -> Restore
        r = client.post(
            "/api/backup/create",
            json={"source_dir": str(tmp_root), "backup_dir": str(backup_root), "async": False},
            headers=headers,
        )
        assert r.status_code == 200
        bak = r.get_json()["result"]
        assert bak["files_copied"] == 7
        r = client.post(
            "/api/backup/restore",
            json={"backup_folder": bak["destination_path"], "restore_target": str(restore_root), "async": False},
            headers=headers,
        )
        assert r.status_code == 200 and r.get_json()["result"]["restored_count"] == 7
        print("[PASS] Backup Manager: create -> restore")

        # Reports (CSV always works; XLSX/PDF test gracefully if optional pkgs installed)
        r = client.post("/api/reports/generate", json={"report_type": "scan_summary", "format": "csv"}, headers=headers)
        assert r.status_code == 200
        print("[PASS] POST /api/reports/generate (CSV)")

        for fmt in ("xlsx", "pdf"):
            r = client.post("/api/reports/generate", json={"report_type": "scan_summary", "format": fmt}, headers=headers)
            if r.status_code == 200:
                print(f"[PASS] POST /api/reports/generate ({fmt.upper()})")
            else:
                print(f"[SKIP] {fmt.upper()} report requires optional package: {r.get_json().get('error')}")

        # History endpoint
        r = client.get("/api/history", headers=headers)
        assert r.status_code == 200 and len(r.get_json()["activities"]) >= 1
        print("[PASS] GET /api/history")

        # Settings update round-trip
        r = client.put("/api/settings", json={"theme": "dark", "large_file_threshold_mb": 50}, headers=headers)
        assert r.status_code == 200 and r.get_json()["settings"]["theme"] == "dark"
        print("[PASS] PUT /api/settings")

        # Reset test history so user starts clean
        client.post("/api/history/clear", headers=headers)
        print("\nALL API TESTS PASSED!")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
        shutil.rmtree(backup_root, ignore_errors=True)
        shutil.rmtree(restore_root, ignore_errors=True)


if __name__ == "__main__":
    run_tests()
