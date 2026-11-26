# E2E Test Infra: Web_ChuongTrinh (VKIT Presentation Web App)

## Test Philosophy
- **Opaque-box, requirement-driven**: Derived strictly from `ORIGINAL_REQUEST.md`, `PROJECT.md` Feature Inventory & Interface Contracts, and the Canva design reference specification. Zero dependency on internal C# class implementation or application source edits; kept completely outside `Web_ChuongTrinh.slnx`.
- **Methodology**: Category-Partition + Boundary Value Analysis (BVA) + Pairwise Combinatorial Testing + Real-World Workload & Responsive Matrix Testing.
- **Isolated & Self-Contained**: Every mutating Admin test creates uniquely prefixed entities and restores/deletes test-created rows (and uploaded test files) via teardown fixtures so seeded VKIT data remains clean across repeated runs.

## Feature Inventory
Every feature (`F1`–`F14`) in `PROJECT.md` is mapped across Tiers 1–4 (minimum thresholds for `N = 14`: Tier 1 `>= 70`, Tier 2 `>= 70`, Tier 3 `>= 14`, Tier 4 `>= 7`):

| # | Feature | Source (requirement) | Tier 1 (≥5) | Tier 2 (≥5) | Tier 3 | Tier 4 |
|---|---|---|:---:|:---:|:---:|:---:|
| F1 | Default Public Entry `/` | `ORIGINAL_REQUEST` R1, AC | 5 | 5 | ✓ | ✓ |
| F2 | Slideshow / Gallery & Click Navigation | `ORIGINAL_REQUEST` R1, Canva Page 1 | 5 | 5 | ✓ | ✓ |
| F3 | Landscape-First Multi-Device Layout | `ORIGINAL_REQUEST` R1, R5, AC | 5 | 5 | ✓ | ✓ |
| F4 | Dynamic Button Navigation Hub (`/hub`) | `ORIGINAL_REQUEST` R2, Canva `page-2` | 5 | 5 | ✓ | ✓ |
| F5 | Circular Back Navigation (`<`) | `PROJECT.md` F5, Canva `page-2` | 5 | 5 | ✓ | ✓ |
| F6 | Guest Child Page Rendering (`/page/{slug}`) | `ORIGINAL_REQUEST` R2, AC | 5 | 5 | ✓ | ✓ |
| F7 | Create Button + Auto-Create Linked Child Page | `ORIGINAL_REQUEST` R2, AC | 5 | 5 | ✓ | ✓ |
| F8 | Edit & Reorder Buttons | `ORIGINAL_REQUEST` R2, R3 | 5 | 5 | ✓ | ✓ |
| F9 | Delete Button -> Cascade Delete/Hide Page | `ORIGINAL_REQUEST` R2, AC | 5 | 5 | ✓ | ✓ |
| F10 | Multi-Type Content Block CRUD | `ORIGINAL_REQUEST` R2, AC | 5 | 5 | ✓ | ✓ |
| F11 | Home Slideshow Image CRUD | `ORIGINAL_REQUEST` R1, R3, AC | 5 | 5 | ✓ | ✓ |
| F12 | Admin Auth & Role Authorization Boundary | `ORIGINAL_REQUEST` R3, AC | 5 | 5 | ✓ | ✓ |
| F13 | SQL Server Provisioning & Seed (`SQL2025_DEV`) | `ORIGINAL_REQUEST` R4, AC | 5 | 5 | ✓ | ✓ |
| F14 | E2E Responsive Matrix & Aesthetic Screenshot Capture | `ORIGINAL_REQUEST` AC, R5 | 5 | 5 | ✓ | ✓ |

## Test Architecture
- **Test Runner**: `pytest` (Python `3.13.17`) + `playwright` (Chromium via local `chrome.exe` or `msedge.exe` `executable_path`, no external browser download) + `sqlcmd` / ODBC verification helpers.
- **Invocation**:
  - Static / collection check (pre-live): `pytest --collect-only -q` inside `D:\VKIT\WEB_ChuongTrinh_VKIT\Web_ChuongTrinh\e2e-tests\`
  - Full live execution: `pytest -v --base-url http://localhost:5190`
  - Screenshot capture (Agent-as-Judge): `pytest -v -m screenshots --base-url http://localhost:5190 --capture-screenshots --screenshot-dir ./artifacts/screenshots` (or standalone `python capture_screenshots.py --base-url http://localhost:5190 --out-dir ./artifacts/screenshots`)
- **Pass/Fail Semantics**: Exit code `0` on full pass; non-zero on any functional failure, unexpected HTTP 5xx, console/pageerror, horizontal overflow (`scrollWidth > innerWidth`), clipped/unclickable primary controls, broken image (`naturalWidth == 0`), or SQL persistence mismatch.
- **Test Case Format**: Parametrized `pytest` modules organized strictly by tier (`tests/tier1_features/`, `tests/tier2_boundaries/`, `tests/tier3_combinations/`, `tests/tier4_scenarios/`) with shared fixtures (`conftest.py`, `helpers/config.py`, `helpers/browser.py`, `helpers/db.py`, `helpers/auth.py`, `helpers/assets.py`).
- **Directory Layout**:
  ```
  D:\VKIT\WEB_ChuongTrinh_VKIT\Web_ChuongTrinh\e2e-tests\
  ├── TEST_INFRA.md
  ├── TEST_READY.md                     (published when gate passes)
  ├── requirements.txt
  ├── pytest.ini
  ├── capture_screenshots.py            (standalone/CLI screenshot runner for Agent-as-Judge)
  ├── conftest.py
  ├── helpers\
  │   ├── __init__.py
  │   ├── config.py                     (BASE_URL, admin creds, viewports, browser detection)
  │   ├── db.py                         (sqlcmd / ODBC verification & isolated test cleanup)
  │   ├── auth.py                       (UI + HTTP login, anti-forgery token extraction, guest contexts)
  │   └── assets.py                     (valid PNG/JPG & invalid file generators in temp dir)
  └── tests\
      ├── __init__.py
      ├── tier1_features\               (F1–F14 isolated happy-path coverage, >=5 cases each)
      ├── tier2_boundaries\             (F1–F14 negative/edge/XSS/auth/upload/404 cases, >=5 each)
      ├── tier3_combinations\           (pairwise cross-feature flows: Admin -> SQL -> Guest -> Delete)
      └── tier4_scenarios\              (4-viewport landscape matrix + end-to-end VKIT conference workflows + screenshot capture)
  ```

## Real-World Application Scenarios (Tier 4)
| # | Scenario | Features Exercised | Complexity |
|---|---|---|---|
| 1 | Guest Kiosk Walkthrough (`/` -> `/hub` -> seeded child pages -> `<` back chain) across 4 viewports | F1, F2, F3, F4, F5, F6, F14 | High |
| 2 | Full Responsive Landscape Matrix (`1024×768`, `1280×800`, `844×390`, `1440×900`): zero overflow, touch target `>= 44px`, no clipping, all images `naturalWidth > 0` | F3, F5, F14 | High |
| 3 | Event Coordinator Publishes New Program Section (Login -> Create Button -> Auto-Page -> Add 4 Block Types -> Guest Verifies -> SQL Check -> Cleanup) | F4, F6, F7, F10, F12, F13 | High |
| 4 | Homepage Gallery Refresh Before Event (Login -> Upload Slide + Reorder -> Guest Sees New Order & Clicks to `/hub` -> Delete Test Slide) | F1, F2, F11, F12, F13 | Medium |
| 5 | Dynamic Hub Curation & Decommissioning (Create Button -> Edit Label/Theme/Order -> Guest Visits -> Delete Button -> Verify 404 & Hidden) | F4, F6, F7, F8, F9, F12 | High |
| 6 | Unauthenticated Intruder Penetration Attempt Across All Admin Routes & Mutations While Public Showcase Works Normally | F1, F4, F6, F12, F13 | Medium |
| 7 | Agent-as-Judge Aesthetic Screenshot Capture (`1280×800` primary + optional `1024×768`, `844×390`, `1440×900` for `/`, `/hub`, `/page/{slug}`) | F1, F2, F3, F4, F5, F6, F14 | Medium |

## Coverage Thresholds
- Tier 1: ≥ 5 cases per feature (≥ 70 total across F1–F14)
- Tier 2: ≥ 5 cases per feature (≥ 70 total across F1–F14)
- Tier 3: ≥ 14 pairwise cross-feature combination tests
- Tier 4: ≥ 7 realistic end-to-end application scenarios + 4-viewport matrix + screenshot capture
- Total minimum target: `>= 161` collected test items.
