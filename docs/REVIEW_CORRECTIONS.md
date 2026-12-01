# Architect Review Corrections (`A2.1 Ground Floor Plan.pdf`)

During the initial `ARCHITECT_REVIEW.md` pass, several claims were made about which room labels exist on `A2.1 Ground Floor Plan.pdf` (`TA-DK-A2.1`, Package `06 - Kitchen and Dining`). Checking the actual PDF text layer reveals the following corrections:

| Claim in Earlier Review | Actual Sheet (`A2.1 Ground Floor Plan.pdf`) | Correction |
|---|---|---|
| Claimed the parser missed `"Dining Hall"`, `"Cold Room"`, and `"Dry Store"`. | **None of those three labels exist on `A2.1`.** | The actual labels on the sheet are `SEATING AREA` (`16985 x 9485 (106 PAX)`), `RECEPTION DESK`, `STORAGE`, `DISH WASH AREA`, `KITCHEN`, `SERVICE COUNTER`, `SERVICE ENTRY`, `WASH AREA` (`HAND WASH AREA 02`), `RAMP`, and four `TOILET` labels. |
| Claimed `A2.1` only had 6 rooms recognised and missed the dining area. | Earlier parser lacked `"seating"`, `"dish wash"`, `"wash area"`, `"service counter"`, `"service entry"`, and `"ramp"` in its room/feature vocabulary, and did not read `(106 PAX)`. | After adding those terms and PAX prefill, the floor-plan parser reads `(106 PAX)` from `16985 x 9485 (106 PAX)` and recognises the actual rooms on `A2.1`. |
| `F-01`..`F-06` on `A2.1` flagged roads, car/2-wheeler parking, legend mismatch, and UGWT (`32`). | Those were false findings caused by running Master Plan checks on a building floor plan (there are no roads, parking legend, or UGWT on `A2.1`). | With the Sheet-Type Gate in place (`floor_plan`), `A2.1` produces **zero** site/road/parking/UGWT findings and runs only floor-plan checks. |
