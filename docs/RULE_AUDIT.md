# Rule Audit Report

**Audit Date:** 2026-12-01  
**Total Rules in Store:** 56  
**Approved Rules Before Audit:** 16  
**Approved Rules Reverted to `DRAFT`:** 16  
**Approved Rules Remaining:** 0

## Findings

All 16 previously `APPROVED` rules were pre-seeded under `approved_by = "Default Baseline"` rather than verified and signed off by a senior architect:
- **10 of 16** belonged to state/local packs (`state_gujarat_cgdcr`, `state_maharashtra_udcpr`, `state_mp_bvr`) and had **no clause ID and no page reference** (`clause_id = None`, `source_page = None`).
- **6 of 16** belonged to `national_nbc_2026` (`SP 7 2026`) and carried pre-filled numeric thresholds without human sign-off or occupancy-specific filtering (`occupancy_filter = "ALL"`).

All 16 rules have been reverted to `DRAFT` (`needs_human_review = 1`, `approved_by = NULL`, `approved_at = NULL`), and the seeder has been updated so newly initialized databases start with `0` pre-approved rules.

## Reverted Rules (16)

| Rule ID | Pack | Title | Clause / Page | Previous Threshold |
|---|---|---|---|---|
| `NBC_NAT_PARAPET_MIN` | `national_nbc_2026` | Minimum terrace parapet wall height | `4.2.17` / p. 2768 | `>= 1.05 m` |
| `NBC_NAT_FLOOR_HEIGHT_MIN` | `national_nbc_2026` | Minimum habitable floor-to-floor height | `4.2` / p. 1569 | `>= 2.75 m` |
| `NBC_NAT_HIGHRISE_HEIGHT_CAP` | `national_nbc_2026` | Building height threshold check (mid-rise cap) | `3.4.1` / p. 2750 | `<= 30.0 m` |
| `NBC_NAT_STAIR_WIDTH_MIN` | `national_nbc_2026` | Minimum internal staircase clear width | `4.4.2.4.3.1` / p. 2777 | `>= 1.25 m` |
| `NBC_NAT_CORRIDOR_WIDTH_MIN` | `national_nbc_2026` | Minimum exit corridor clear width | `4.4.2.4.2` / p. 2777 | `>= 1.2 m` |
| `NBC_NAT_TRAVEL_DIST_MAX` | `national_nbc_2026` | Maximum travel distance to nearest exit | `4.4.2.2` / p. 2772 | `<= 22.5 m` |
| `NBC_NAT_ACCESS_ROAD_MIN` | `national_nbc_2026` | Minimum fire tender access road clear width | `3.2.2` / p. 2749 | `>= 6.0 m` |
| `GJ_CGDCR_PARAPET_MIN` | `state_gujarat_cgdcr` | Gujarat CGDCR minimum parapet wall height | None / None | `>= 1.15 m` |
| `GJ_CGDCR_FLOOR_HEIGHT_MIN` | `state_gujarat_cgdcr` | Gujarat CGDCR minimum habitable floor height | None / None | `>= 2.9 m` |
| `GJ_CGDCR_WINDOW_WIDTH_MIN` | `state_gujarat_cgdcr` | Gujarat CGDCR minimum habitable window opening width | None / None | `>= 0.9 m` |
| `MH_UDCPR_PARAPET_MIN` | `state_maharashtra_udcpr` | Maharashtra UDCPR minimum terrace parapet height | None / None | `>= 1.2 m` |
| `MH_UDCPR_STAIR_WIDTH_MIN` | `state_maharashtra_udcpr` | Maharashtra UDCPR minimum multi-storey residential stair width | None / None | `>= 1.2 m` |
| `MP_BVR_PARAPET_MIN` | `state_mp_bvr` | MP Bhumi Vikas minimum terrace parapet height | None / None | `>= 1.05 m` |
| `MP_BVR_FLOOR_HEIGHT_MIN` | `state_mp_bvr` | MP Bhumi Vikas minimum clear storey height | None / None | `>= 2.8 m` |
| `MP_BVR_ACCESS_ROAD_MIN` | `state_mp_bvr` | MP Bhumi Vikas minimum internal access road width | None / None | `>= 7.5 m` |
| `MP_BVR_BUFFER_MIN` | `state_mp_bvr` | Minimum site perimeter open buffer / setback | None / None | `>= 9.0 m` |
