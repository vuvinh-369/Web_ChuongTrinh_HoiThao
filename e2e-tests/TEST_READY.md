# E2E Test Suite Ready

## Test Runner
- Command: `cd D:\VKIT\WEB_ChuongTrinh_VKIT\Web_ChuongTrinh\e2e-tests && .\.venv\Scripts\python.exe -m pytest -v --base-url http://localhost:5190`
- Screenshot Capture Command (Agent-as-Judge `1280×800` + optional `--all-viewports`):
  - Via pytest: `.\.venv\Scripts\python.exe -m pytest -v -m screenshots --base-url http://localhost:5190 --capture-screenshots --screenshot-dir .\artifacts\screenshots`
  - Standalone CLI: `.\.venv\Scripts\python.exe capture_screenshots.py --base-url http://localhost:5190 --out-dir .\artifacts\screenshots`
- Offline Collection Check (verified): `.\.venv\Scripts\python.exe -B -m pytest --collect-only -q` -> `169 tests collected in 0.46s` (exit code `0`)
- Browser Runtime: Auto-detects local `C:\Program Files\Google\Chrome\Application\chrome.exe` (or `msedge.exe`) via Playwright `executable_path`; no Playwright Chromium download required.
- SQL Server Verification: `helpers/db.py` (`SqlDbClient`) connects to `DESKTOP-C5LJ9BM\SQL2025_DEV` (`Web_ChuongTrinh_VKIT`, Windows Auth, `Encrypt=yes;TrustServerCertificate=yes`) via `pyodbc` (ODBC Driver 18/17) with automatic `lpc:` Shared Memory retry and `SQLCMD.EXE` fallback.
- Expected: All 169 tests pass with exit code `0` when executed unsandboxed against live `Web_ChuongTrinh` + `Web_ChuongTrinh_VKIT`.

## Coverage Summary
| Tier | Count | Description |
|---|---:|---|
| 1. Feature Coverage | 70 | 5 isolated happy-path tests per feature (`F1`–`F14`) |
| 2. Boundary & Corner | 70 | 5 negative, boundary, 404, auth/CSRF, XSS, and upload tests per feature (`F1`–`F14`) |
| 3. Cross-Feature | 16 | Pairwise end-to-end flows (`Admin` CRUD -> `SQL` -> `Guest` -> `Delete` -> `404`, block move/XSS, etc.) |
| 4. Real-World Application | 13 | 7 real-world scenarios (`s01`–`s07`), including 4-viewport landscape matrix (`1024×768`, `1280×800`, `844×390`, `1440×900`) and `1280×800` screenshot capture (`home_1280x800.png`, `hub_1280x800.png`, `page_1280x800.png`) |
| **Total** | **169** | **Requirement-driven opaque-box suite (`>= 161` threshold)** |

## Feature Checklist
| Feature | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|:---:|:---:|:---:|:---:|
| F1. Default Public Entry `/` | 5 | 5 | ✓ | ✓ |
| F2. Slideshow / Gallery & Click Navigation | 5 | 5 | ✓ | ✓ |
| F3. Landscape-First Multi-Device Layout | 5 | 5 | ✓ | ✓ |
| F4. Dynamic Button Navigation Hub (`/hub`) | 5 | 5 | ✓ | ✓ |
| F5. Circular Back Navigation (`<`) | 5 | 5 | ✓ | ✓ |
| F6. Guest Child Page Rendering (`/page/{slug}`) | 5 | 5 | ✓ | ✓ |
| F7. Create Button + Auto-Create Linked Child Page | 5 | 5 | ✓ | ✓ |
| F8. Edit & Reorder Buttons | 5 | 5 | ✓ | ✓ |
| F9. Delete Button -> Cascade Delete/Hide Page | 5 | 5 | ✓ | ✓ |
| F10. Multi-Type Content Block CRUD | 5 | 5 | ✓ | ✓ |
| F11. Home Slideshow Image CRUD | 5 | 5 | ✓ | ✓ |
| F12. Admin Auth & Role Authorization Boundary | 5 | 5 | ✓ | ✓ |
| F13. SQL Server Provisioning & Seed (`SQL2025_DEV`) | 5 | 5 | ✓ | ✓ |
| F14. E2E Responsive Matrix & Aesthetic Capture | 5 | 5 | ✓ | ✓ |

## Verification & Notes for M5 Live Execution
- **Gate Verdict**: Iteration 2 Verification Wave passed (`reviewer_2` **APPROVE**, `challenger_2` **CONFIRM / APPROVE**, `auditor_2` **CLEAN**).
- **Decoupling**: `Web_ChuongTrinh.slnx` and `Web_ChuongTrinh/` were not modified; all test code resides under `D:\VKIT\WEB_ChuongTrinh_VKIT\Web_ChuongTrinh\e2e-tests\`.
- **Sandbox Execution Note**: Inside restricted tool sandboxes, `sync_playwright().start()` (`ProactorEventLoop` loopback socketpair) and SQL Shared Memory IPC (`[5]`) are blocked; run the live M5 suite unsandboxed once M3 + M4 are running.
- **Minor Awareness Notes**:
  - `helpers/auth.py` `action_hint = f"blocks/edit/{block_id}"` uses substring match (harmless on current fresh-page tests, worth anchoring if a page ever renders >= 10 inline block edit forms).
  - `test_f11_03` checks `title in content or str(row["ImagePath"]) in content` where `ImagePath` reuses `seeded[0]["ImagePath"]` alongside SQL row verification.
