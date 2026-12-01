from fastapi import APIRouter, Body, HTTPException
from ..db.database import db_session

router = APIRouter(prefix="/api/checklist", tags=["checklist"])

VALID_ASSESSMENT_STATUSES = {
    "NOT_STARTED",
    "PASS",
    "FAIL",
    "REVIEW_REQUIRED",
    "NOT_APPLICABLE",
}

CHECKLIST_ITEMS = [
    # 13 Internal Checks
    {
        "id": "INT-01",
        "scope": "Internal",
        "title": "Occupancy classification & building height",
        "rule_source": "NBC_2026",
        "inputs": "Building occupancy group, height, storeys",
        "note": "Determines applicability across egress, lifts, and fire protection.",
        "clauses": [{"clause_no": "1.2", "page": 2739}, {"clause_no": "3.1", "page": 2748}],
    },
    {
        "id": "INT-02",
        "scope": "Internal",
        "title": "Number of fire exits & exit arrangement",
        "rule_source": "NBC_2026",
        "inputs": "Floor plans, occupant load, floor area",
        "note": "Occupant load & capacity tables on p. 2769-2774 (read on page image).",
        "clauses": [{"clause_no": "4.2.4", "page": 2766}, {"clause_no": "4.3", "page": 2769}, {"clause_no": "4.4.2.1", "page": 2771}],
    },
    {
        "id": "INT-03",
        "scope": "Internal",
        "title": "Maximum travel distance & dead-end corridor",
        "rule_source": "NBC_2026",
        "inputs": "Egress path lengths, sprinkler status",
        "note": "Travel distance table on p. 2775-2776 (read on page image).",
        "clauses": [{"clause_no": "4.4.2.2", "page": 2772}],
    },
    {
        "id": "INT-04",
        "scope": "Internal",
        "title": "Internal staircase widths, treads, risers & headroom",
        "rule_source": "NBC_2026",
        "inputs": "Staircase layers, flight width, tread/riser",
        "note": "Headroom diagram Fig. 8 on p. 2768.",
        "clauses": [{"clause_no": "4.4.2.4.3.1", "page": 2777}, {"clause_no": "4.4.2.4.3.2", "page": 2778}],
    },
    {
        "id": "INT-05",
        "scope": "Internal",
        "title": "Corridor & exit passageway clear width and height",
        "rule_source": "NBC_2026",
        "inputs": "Corridor polylines, clear ceiling height",
        "note": "Aggregate exit doorway width rule.",
        "clauses": [{"clause_no": "4.2.11", "page": 2767}, {"clause_no": "4.4.1", "page": 2771}, {"clause_no": "4.4.2.4.2", "page": 2777}],
    },
    {
        "id": "INT-06",
        "scope": "Internal",
        "title": "Exit doorway clear width, height, swing & fire rating",
        "rule_source": "NBC_2026",
        "inputs": "Door blocks, schedule, fire rating",
        "note": "Landing door swing diagram Fig. 7 on p. 2767.",
        "clauses": [{"clause_no": "4.2.7", "page": 2766}, {"clause_no": "4.2.9", "page": 2766}, {"clause_no": "4.4.2.4.1", "page": 2774}],
    },
    {
        "id": "INT-07",
        "scope": "Internal",
        "title": "Egress ramps (slope, landings, handrails)",
        "rule_source": "NBC_2026",
        "inputs": "Ramp gradient, landing dimensions",
        "note": "Applies to exit ramps (excludes basement parking ramps).",
        "clauses": [{"clause_no": "4.2.12", "page": 2767}, {"clause_no": "4.2.18", "page": 2768}, {"clause_no": "4.4.2.4.3.5", "page": 2779}],
    },
    {
        "id": "INT-08",
        "scope": "Internal",
        "title": "Fire compartmentation, pressurization & refuge areas",
        "rule_source": "NBC_2026",
        "inputs": "Floor plate area, refuge floor, height",
        "note": "Pressurization & compartmentation tables on p. 2783-2785 (read on page image).",
        "clauses": [{"clause_no": "4.4.2.5", "page": 2782}, {"clause_no": "4.5.3", "page": 2784}, {"clause_no": "4.7.8", "page": 2789}],
    },
    {
        "id": "INT-09",
        "scope": "Internal",
        "title": "Basement exits & clear ceiling height",
        "rule_source": "NBC_2026",
        "inputs": "Basement plan, exit count, clear height",
        "note": "Separate basement staircase and protected fire doors.",
        "clauses": [{"clause_no": "4.2.19.1", "page": 2768}, {"clause_no": "4.2.19.2", "page": 2768}, {"clause_no": "4.2.19.5", "page": 2769}],
    },
    {
        "id": "INT-10",
        "scope": "Internal",
        "title": "Natural lighting & daylighting in habitable spaces",
        "rule_source": "NBC_2026",
        "inputs": "Room areas, window sizes",
        "note": "Illuminance & sky component tables in Part D-1 (read on page image).",
        "clauses": [{"clause_no": "3.6", "page": 1540}, {"clause_no": "4.2", "page": 1569}, {"clause_no": "4.2.4", "page": 1570}],
    },
    {
        "id": "INT-11",
        "scope": "Internal",
        "title": "Natural ventilation & operable openings",
        "rule_source": "NBC_2026",
        "inputs": "Operable window area, room orientation",
        "note": "Design charts & free area tables in Part D-1 (read on page image).",
        "clauses": [{"clause_no": "3.8", "page": 1540}, {"clause_no": "5.4", "page": 1600}, {"clause_no": "5.4.3.1", "page": 1601}],
    },
    {
        "id": "INT-12",
        "scope": "Internal",
        "title": "Sanitary fixture counts (WCs, urinals, wash basins)",
        "rule_source": "NBC_2026",
        "inputs": "Occupancy count, toilet/fixture schedule",
        "note": "Occupancy-wise Tables 1-17 on p. 2591-2607 (read on page image).",
        "clauses": [{"clause_no": "4.2.2", "page": 2590}, {"clause_no": "4.2.4", "page": 2590}, {"clause_no": "4.2.5", "page": 2590}],
    },
    {
        "id": "INT-13",
        "scope": "Internal",
        "title": "Lift provision, accessibility & fireman's lift",
        "rule_source": "NBC_2026",
        "inputs": "Storeys, height, lift car/lobby sizes",
        "note": "Lift planning tables in Part D-5A (read on page image).",
        "clauses": [{"clause_no": "3.4", "page": 2222}, {"clause_no": "9.4", "page": 2319}, {"clause_no": "11.8", "page": 2329}],
    },
    # 10 External / Site & Services Checks
    {
        "id": "EXT-01",
        "scope": "External",
        "title": "Floor Area Ratio (FAR / FSI)",
        "rule_source": "LOCAL_RULES",
        "inputs": "Plot area, total built-up area",
        "note": "Not in SP 7 2026 (excluded per Foreword p. 6). Requires local authority DCR / GDCR.",
        "clauses": [{"clause_no": "4.4.2.4.3.1", "page": 2777}],
    },
    {
        "id": "EXT-02",
        "scope": "External",
        "title": "Ground coverage & open spaces / setbacks",
        "rule_source": "LOCAL_RULES",
        "inputs": "Master plan, plot boundary, building footprints",
        "note": "Not in SP 7 2026 (excluded per Foreword p. 6). Requires local authority DCR / GDCR.",
        "clauses": [],
    },
    {
        "id": "EXT-03",
        "scope": "External",
        "title": "Vehicular parking & mechanical parking systems",
        "rule_source": "LOCAL_RULES",
        "inputs": "Master plan, basement parking layout",
        "note": "Parking norms excluded per Foreword p. 6; mechanical system rules in Part D-5C.",
        "clauses": [{"clause_no": "4.2", "page": 2428}, {"clause_no": "4.3", "page": 2432}],
    },
    {
        "id": "EXT-04",
        "scope": "External",
        "title": "Fire tender movement & external access road width",
        "rule_source": "LOCAL_RULES",
        "inputs": "Master plan, road section, turning radii",
        "note": "General reference in Part A Annex A (p. 49); specific road widths come from local fire norms.",
        "clauses": [],
    },
    {
        "id": "EXT-05",
        "scope": "External",
        "title": "External staircases & facade opening protection",
        "rule_source": "NBC_2026",
        "inputs": "Site plan, external stair separation",
        "note": "Opening protection diagram Fig. 14 on p. 2781.",
        "clauses": [{"clause_no": "4.4.2.4.3.4", "page": 2779}],
    },
    {
        "id": "EXT-06",
        "scope": "External",
        "title": "Firefighting water storage tanks & pump house",
        "rule_source": "NBC_2026",
        "inputs": "Master plan utility block, tank volume",
        "note": "Fire installation Tables 7A-7M on p. 2791-2821 (read on page image).",
        "clauses": [{"clause_no": "5.1.2", "page": 2823}],
    },
    {
        "id": "EXT-07",
        "scope": "External",
        "title": "Domestic water demand, storage & recycling",
        "rule_source": "NBC_2026",
        "inputs": "Population, occupancy, tank capacities",
        "note": "Water requirement Table 1 on p. 2522 (read on page image).",
        "clauses": [{"clause_no": "4.2", "page": 2524}, {"clause_no": "4.2.5", "page": 2525}, {"clause_no": "4.3", "page": 2525}],
    },
    {
        "id": "EXT-08",
        "scope": "External",
        "title": "Solid waste collection room & refuse chute space",
        "rule_source": "NBC_2026",
        "inputs": "Master plan / ground floor utility space",
        "note": "Waste sorting, chutes, and collection room layout.",
        "clauses": [{"clause_no": "4.2", "page": 2693}, {"clause_no": "4.3", "page": 2693}, {"clause_no": "4.3.4", "page": 2695}],
    },
    {
        "id": "EXT-09",
        "scope": "External",
        "title": "Landscape / green cover / tree plantation",
        "rule_source": "LOCAL_RULES",
        "inputs": "Master plan landscape polygons",
        "note": "Not in SP 7 2026 (Part 10 Landscaping taken out per Foreword p. 6-7).",
        "clauses": [],
    },
    {
        "id": "EXT-10",
        "scope": "External",
        "title": "Rainwater harvesting & percolation wells",
        "rule_source": "CONSULTANT_INPUT",
        "inputs": "Site drainage plan, roof area, recharge pits",
        "note": "Recharge overview in Part E-2; well count & sizing require local rules / MEP consultant.",
        "clauses": [{"clause_no": "4.7", "page": 2655}],
    },
]


@router.get("")
def get_checklist():
    enriched = []
    with db_session() as conn:
        status_rows = conn.execute(
            "SELECT key, value FROM app_settings WHERE key LIKE 'chk_status:%'"
        ).fetchall()
        status_map = {r["key"].split(":", 1)[1]: r["value"] for r in status_rows}

        for item in CHECKLIST_ITEMS:
            resolved_clauses = []
            for cref in item["clauses"]:
                row = conn.execute(
                    "SELECT id, clause_no, page_num, has_table, has_figure FROM clauses WHERE clause_no = ? AND page_num = ? LIMIT 1",
                    (cref["clause_no"], cref["page"]),
                ).fetchone()
                if not row:
                    row = conn.execute(
                        "SELECT id, clause_no, page_num, has_table, has_figure FROM clauses WHERE clause_no = ? ORDER BY ABS(page_num - ?) LIMIT 1",
                        (cref["clause_no"], cref["page"]),
                    ).fetchone()
                resolved_clauses.append({
                    "clause_no": cref["clause_no"],
                    "page": row["page_num"] if row else cref["page"],
                    "clause_id": row["id"] if row else None,
                    "has_table": bool(row["has_table"]) if row else False,
                    "has_figure": bool(row["has_figure"]) if row else False,
                })
            assessment_status = status_map.get(item["id"], "NOT_STARTED")
            if assessment_status not in VALID_ASSESSMENT_STATUSES:
                assessment_status = "NOT_STARTED"
            enriched.append({
                "id": item["id"],
                "scope": item["scope"],
                "title": item["title"],
                "rule_source": item["rule_source"],
                "inputs": item["inputs"],
                "note": item["note"],
                "assessment_status": assessment_status,
                "clauses": resolved_clauses,
            })

    completed_count = sum(1 for x in enriched if x["assessment_status"] != "NOT_STARTED")
    return {
        "total": len(enriched),
        "completed_count": completed_count,
        "internal_count": sum(1 for x in enriched if x["scope"] == "Internal"),
        "external_count": sum(1 for x in enriched if x["scope"] == "External"),
        "items": enriched,
    }


@router.put("/{item_id}/status")
def update_checklist_status(item_id: str, payload: dict = Body(...)):
    known_ids = {item["id"] for item in CHECKLIST_ITEMS}
    if item_id not in known_ids:
        raise HTTPException(status_code=404, detail=f"Checklist item '{item_id}' not found.")
    status = str(payload.get("assessment_status") or "NOT_STARTED").strip().upper()
    if status not in VALID_ASSESSMENT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid assessment_status '{status}'.",
        )
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (f"chk_status:{item_id}", status),
        )
    return {"id": item_id, "assessment_status": status}
