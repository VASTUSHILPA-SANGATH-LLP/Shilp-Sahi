# Shilp Sahi — Archicad Modeling & Compliance Checklist Guide

**Prepared for:** Architectural Team & Senior Review  
**Purpose:** Explains what Shilp Sahi checks against NBC 2026 (SP 7) and project checklists, what needs to be placed in Archicad (**Zones** or **Objects / Tags**) for automatic detection, what is entered **manually**, and what is read **automatically** from your model.

---

## 1. Items Requiring Archicad Zones (Place & Name with the Zone Tool)

Place these using the **Archicad Zone Tool** with clear room/area names so Shilp Sahi can read their area and dimensions automatically.

| Checklist Item | How to Model in Archicad | What Shilp Sahi Reads |
|---|---|---|
| **Corridor / Passage Clear Width** | Place a **Zone** covering each corridor, passage, hallway, lobby, foyer, or verandah. Name it with words like `Corridor`, `Passage`, `Hallway`, `Lobby`, or `Foyer`. | Measures the narrowest clear width of every corridor Zone and flags any below the required limit. |
| **Minimum Habitable Room Area** | Place a **Zone** inside each habitable room (e.g. `Bedroom`, `Living`, `Dining`, `Guest Room`, `Study`). Non-habitable rooms (`Toilet`, `WC`, `Pantry`, `Store`, `Shaft`) are excluded automatically. | Checks the floor area of every habitable room against minimum area standards. |
| **Service Duct / Shaft Size** | Place a **Zone** (or Shaft Object) named `Duct`, `Service Shaft`, `Plumbing Shaft`, or `Electrical Shaft`. | Reads the minimum clear dimension of each service duct/shaft. |
| **Area of Dense Landscape** *(Masterplan)* | On the site/masterplan model, place **Zones** named `Landscape`, `Green`, `Garden`, `Lawn`, or `Plantation`. | Sums total landscaped area across all landscape Zones. |
| **Plot Area** *(Masterplan)* | Place a boundary **Zone** named `Plot`, `Site Area`, or `Site Boundary`. | Reads total site plot area. |
| **FAR (Floor Area Ratio)** *(Masterplan)* | Requires both the **Plot Zone** above and **Floor / Room Zones** across all building storeys. | Automatically divides total built-up Zone area by the Plot Zone area. |

---

## 2. Items Requiring Archicad Objects or Element Tags / Ratings

Place these using standard **Archicad Library Objects**, or set the element's **ID / Layer / Fire Rating** in Archicad's settings.

### A. Sanitary & Internal Amenities (Library Objects)

| Checklist Item | How to Model in Archicad | What Shilp Sahi Reads |
|---|---|---|
| **Water Closets (WC)** | Place standard WC / Toilet / Commode **Objects**. | Counts all WCs and checks them against Male & Female design population. |
| **Urinals** | Place standard Urinal **Objects**. | Counts all urinals and checks them against Male design population. |
| **Wash Basins / Sinks** | Place Wash Basin / Sink **Objects**. | Counts all wash basins and checks them against total design population. |
| **Drinking Water Points** | Place Water Cooler / Drinking Fountain / Water Dispenser **Objects** (named `Drinking`, `Water Cooler`, `Fountain`, or `RO Purifier`). | Counts drinking water points per story with exact location. |
| **Waiting Chairs / Seating** | Place Chair, Sofa, Bench, or Seating **Objects** (named `Waiting`, `Chair`, `Sofa`, `Bench`, or `Couch`). | Counts waiting/seating capacity by story. |

### B. Vertical Circulation, Fire & Structural Tags

| Checklist Item | How to Model in Archicad | What Shilp Sahi Reads |
|---|---|---|
| **Number of Lifts** | Place a Lift / Elevator **Object**, a **Zone** named `Lift` / `Elevator`, or a **Lift Door** object. | Counts lifts and lists their storey locations. |
| **No. & Location of Fire Doors** | Set the **Fire Resistance Rating** in Archicad's Door Settings (e.g. `120 min`, `2 hr`, `FD60`), or include `Fire Door` / `FD` in the Door ID or Layer name. | Lists every fire door, its fire rating, clear width, and storey. |
| **Number of Expansion Joints** | Place the expansion joint element/marker on a Layer or Element ID containing `Expansion Joint`, `Exp Joint`, or `EJ-`. | Counts expansion joints and records their storey locations. |

### C. Site & Masterplan Objects *(when checking a Site / Masterplan Model)*

| Checklist Item | How to Model in Archicad | What Shilp Sahi Reads |
|---|---|---|
| **Car Parking Spaces** | Place Car / Parking **Objects** (`Car`, `Parking`, `Sedan`, `SUV`, `Vehicle`). | Counts car parking bays across the site. |
| **Two-Wheeler Parking Spaces** | Place Two-Wheeler / Bike **Objects** (`Two Wheeler`, `Scooter`, `Motorcycle`, `Bike Parking`). | Counts two-wheeler bays across the site. |
| **Total Parking Provided** | Automatically summed from Car + Two-Wheeler parking objects above. | Reports combined parking count. |
| **Number of Percolating Wells** | Place Rainwater Harvesting / Percolation **Objects** (`Percolating`, `Recharge Well`, `Rainwater Pit`, `RWH Pit`, `Soak Pit`). | Counts all percolating wells / recharge pits. |

---

## 3. Items Requiring Manual Input (Not Modeled or Not Readable from Geometry)

These items are either **design assumptions** (such as occupancy population), **consultant specifications**, or **2D geometric curves/paths** that Archicad does not expose as measurable parameters. You can enter them in **Step 2 (Architect & Site Inputs)** using the **+ Add Manual Parameter** search button whenever needed.

| Checklist Item | Category | Why Manual Input Is Needed |
|---|---|---|
| **Male Population (Design)** | Population | Design occupant count cannot be inferred from walls/doors; required for NBC sanitary fixture checks. |
| **Female Population (Design)** | Population | Required alongside Male Population for NBC WC, urinal, and wash basin counts. |
| **Max Travel Distance** | Internal Layout | Actual walking path distance to the nearest exit must be measured along the corridor path. |
| **Staircase Landing Width** | Internal Layout | Entered manually if the Archicad Stair library part does not expose a landing width property (otherwise auto-read). |
| **Width of Road** | External Masterplan | Entered manually on building-only models (where the surrounding township road is not modeled). |
| **Turning Radius of Road** | External Masterplan | Curved road radii are not exposed by Archicad's data interface; verify and enter from site layout. |
| **Fire Truck Movement Clearance** | External Masterplan | Swept-path and turning clearance around building corners require architect/fire-consultant verification. |
| **Distance Between Two Buildings** | External Masterplan | Entered manually on single-building models (measuring gap to adjacent buildings on the masterplan). |
| **Perimeter Buffer / Setback & Front Setback** | External Masterplan | Site boundary setbacks are entered from the sanctioned site plan. |
| **Fire Water Tank Capacity (Litres)** | Services *(As per Consultant)* | Tank volume in litres is a MEP/fire consultant specification, not stored in architectural wall/slab geometry. |
| **Domestic Water Tank Capacity (Litres)** | Services *(As per Consultant)* | Tank volume in litres is a PHE consultant specification. |

---

## 4. Automatically Scraped from Archicad (Zero Extra Modeling Needed)

Shilp Sahi extracts all of the following **directly from your normal architectural model** as soon as you click **Extract from Live Archicad Model** — and lets you click **Select in Archicad** on any item or failing element to jump straight to it in 2D/3D.

| Parameter | What Shilp Sahi Automatically Reads |
|---|---|
| **Number of Stairs** | Counts every real staircase in the model (automatically ignoring template/legend storeys) and lists each stair by ID and storey. |
| **Staircase Clear Width** | Reads the flight width of every staircase, flags any narrower than required, and lets you select individual or all failing stairs in Archicad. |
| **Minimum Door Clear Width** | Checks the clear width of every door in the building, lists all doors from narrowest to widest, and flags non-compliant doors. |
| **Number of Exits (Ground Floor)** | Evaluates ground-floor doors `>= 0.9 m` wide (checking Exterior position and open-side exterior exposure while excluding toilets/balconies/interior room doors). |
| **Number of Window Openings** | Counts every non-template window in the model with storey breakdown. |
| **Minimum Window Width** | Checks the width of every window in the building and lists all windows individually. |
| **Parapet Height** | Detects parapet walls and railings on upper/terrace slabs, checks every segment against minimum height (e.g. `>= 1.05 m`), and highlights all failing parapet segments in Archicad. |
| **Building Height** | Measures overall height from ground level to the highest structural wall, slab, or roof element on the main building. |
| **Number of Floors / Storeys** | Counts habitable storeys from Ground Floor up to below Terrace/Roof (excluding basement, mumty/overhead tank, and template storeys). |
| **Floor-to-Floor Height** | Reads elevation spans between habitable storeys directly from Archicad Story Settings (falling back to structural slab levels if needed). |
| **Suggested Occupancy Group** | Infers building occupancy (Residential, Business, Educational, Assembly, Institutional) from placed furniture and fixtures, which you can confirm or change in Step 2. |

---

### Quick Tip for Architects
- **If an item shows up in Step 2 under "Auto-Extracted":** It was already read live from your model — click **Inspect elements** to verify individual IDs, storeys, and measurements.
- **If an item is missing:** Check Sections **1** or **2** above to see whether placing an **Archicad Zone**, **Object**, or **Fire Rating** will automate it, or click **+ Add Manual Parameter** in Step 2 to type it in directly.
