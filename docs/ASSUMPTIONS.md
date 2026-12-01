# Design Assumptions & Decisions

1. **Project Directory & Source PDF Auto-Discovery**
   - The repository is placed at `D:\Sangath Intenship\Project 1\nbc-checker\`, keeping the 125 MB BIS-licensed `sp7_2026_nbc.pdf` outside the git repository to prevent accidental commits of licensed content.
   - The backend auto-discovers `sp7_2026_nbc.pdf` across `../sp7_2026_nbc.pdf`, `../../sp7_2026_nbc.pdf`, `./data/sp7_2026_nbc.pdf`, or a user-specified path in Settings.

2. **NBC 2026 (SP 7) Scope vs. Traditional NBC 2016**
   - Per the SP 7 2026 Foreword (p. 6), administrative/land-use DCRs (FAR, ground coverage, setbacks, parking norms, and Part 3 habitable room prescriptive dimensions) were excluded from SP 7 2026 NBCS as state/municipal subjects.
   - Accordingly, seeded candidate rules focus on the measurable architectural provisions actually present in SP 7 2026: **Part F** (Fire & Life Safety: staircases, risers, treads, handrails, headroom, corridors, dead-end length, exit doors, travel distance, number of exits, ramps, compartmentation), **Part D Sec 1** (Lighting & Natural Ventilation), and **Part E Sec 1–2** (Water Supply & Sanitary Fixtures).

3. **Python 3.13 Compatibility & Virtual Environment**
   - All backend dependencies (`fastapi==0.136.1`, `uvicorn==0.47.0`, `pydantic==2.13.3`, `pymupdf==1.26.7`, `openpyxl==3.1.5`, `pandas==2.3.2`, `ezdxf==1.4.5`, `pyyaml==6.0.3`, `httpx==0.28.1`, `pytest==9.0.2`) were verified to have native Python 3.13 wheels on Windows 11.
   - `sqlite3` from Python's standard library (with FTS5 enabled and WAL mode) is used directly instead of an external ORM to minimize dependencies and keep SQL queries transparent and fast.

4. **Frontend Build & Runtime**
   - Built with React + Vite + TypeScript + Tailwind CSS + shadcn/ui-style accessible components (`lucide-react`, `clsx`, `tailwind-merge`).
   - Production static assets are compiled into `frontend/dist/` and served directly by FastAPI, so Node.js is not required at runtime when launching via `Start.bat`.

5. **DWG & Vector PDF Graceful Degradation**
   - Neither ODA File Converter nor AutoCAD is installed by default. DWG uploads check for a configured or standard-path `ODAFileConverter.exe`; if absent, the API returns a clear, actionable message instructing the architect to export as DXF or configure ODA File Converter in Settings.
   - Vector PDF floor-plan parsing is marked **beta**, extracts text/dimension strings heuristically, and caps all extracted fact confidence at `0.5` so every PDF-derived check defaults to `REVIEW_REQUIRED` (never auto-`PASS` or auto-`FAIL`).
