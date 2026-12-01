# Design Assumptions & Decisions

1. **Project Directory & Source PDF Auto-Discovery**
   - The repository is placed at `D:\Sangath Intenship\Project 1\nbc-checker\`, keeping the 125 MB BIS-licensed `sp7_2026_nbc.pdf` outside the git repository to prevent accidental commits of licensed content.
   - The backend auto-discovers `sp7_2026_nbc.pdf` across `../sp7_2026_nbc.pdf`, `../../sp7_2026_nbc.pdf`, `./data/sp7_2026_nbc.pdf`, or a user-specified path in Settings.

2. **NBC 2026 (SP 7) Scope & Prioritized Sections**
   - Per the SP 7 2026 Foreword (p. 6), administrative/land-use DCRs (FAR, ground coverage, setbacks, parking norms, and Part 3 habitable room prescriptive dimensions) were excluded from SP 7 2026 NBCS as state/municipal subjects.
   - Following the confirmed compliance selector scope, target ingestion tables and candidate rules cover:
     - **High Priority:** Part F Fire & Life Safety (p. 2731–2974), Part D Sec 1 Lighting & Natural Ventilation (p. 1525–1640), Part E Sec 2 Drainage & Sanitation (p. 2569–2682).
     - **Medium Priority:** Part E Sec 1 Water Supply (p. 2505–2568), Part D Sec 5 Lifts/Escalators/Parking (p. 2203–2458), Part E Sec 3 Solid Waste Management (p. 2683–2704).

3. **Python 3.13 Compatibility & Virtual Environment**
   - All backend dependencies (`fastapi==0.136.1`, `uvicorn==0.47.0`, `pydantic==2.13.3`, `pymupdf==1.26.7`, `openpyxl==3.1.5`, `pandas==2.3.2`, `ezdxf==1.4.5`, `pyyaml==6.0.3`, `httpx==0.28.1`, `pytest==9.0.2`) were verified to have native Python 3.13 wheels on Windows 11.
   - `sqlite3` from Python's standard library (with FTS5 enabled and WAL mode) is used directly instead of an external ORM to minimize dependencies and keep SQL queries transparent and fast.

4. **Frontend Stack (Option B — Zero-Build Static Web UI)**
   - User-approved **Option B**: FastAPI directly serves zero-build static `frontend/index.html`, modular ES6 JavaScript (`frontend/static/js/`), and a self-contained shadcn-inspired CSS design system (`frontend/static/css/styles.css`) with inline SVG icons — eliminating `node_modules`, `npm install`, Vite build steps, and external CDN requests so the app works 100% offline and can be edited and refreshed instantaneously.

5. **DWG & Vector PDF Graceful Degradation**
   - Neither ODA File Converter nor AutoCAD is installed by default. DWG uploads check for a configured or standard-path `ODAFileConverter.exe`; if absent, the API returns a clear, actionable message instructing the architect to export as DXF or configure ODA File Converter in Settings.
   - Vector PDF floor-plan parsing is marked **beta**, extracts text/dimension strings heuristically, and caps all extracted fact confidence at `0.5` so every PDF-derived check defaults to `REVIEW_REQUIRED` (never auto-`PASS` or auto-`FAIL`).
