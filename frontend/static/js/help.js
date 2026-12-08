export function createHelpView() {
  return {
    mount(root) {
      root.innerHTML = `
        <div class="col gap-2">
          <div class="card">
            <h2 class="section-title">How to run a compliance check</h2>
            <div class="col gap-1 t-sm">
              <div><strong>1. Connect to Archicad:</strong> Open your model in Archicad 29, select active rule books in <strong>New check</strong>, and click <strong>Connect &amp; extract</strong>.</div>
              <div><strong>2. Review parameters:</strong> Inspect extracted BIM values and enter any unmodeled inputs (fire ratings, MEP tanks, setbacks) grouped by building feature.</div>
              <div><strong>3. Review findings:</strong> Open <strong>Results</strong> to inspect issues, highlight elements directly in Archicad, check <strong>Formulas</strong> for how each value was calculated, or export Excel and 1-page Audit PDF reports.</div>
            </div>
          </div>

          <div class="card">
            <h2 class="section-title">Source viewer highlight legend</h2>
            <p class="card-desc mb-2">Regions use border-only outlines so underlying SP 7 text and diagrams stay readable.</p>
            <div class="col gap-1 t-sm">
              <span class="legend-item"><i class="swatch swatch-clause"></i>Solid accent border — Selected clause prose</span>
              <span class="legend-item"><i class="swatch swatch-table"></i>Dashed amber border — Detected table region</span>
              <span class="legend-item"><i class="swatch swatch-figure"></i>Dashed green border — Detected figure or diagram</span>
            </div>
          </div>

          <div class="card">
            <h2 class="section-title">Compliance statuses</h2>
            <div class="col gap-1 mt-1">
              <div class="list-card row between wrap gap-2">
                <span class="badge badge-pass">Meets rule</span>
                <span class="t-sm muted grow">Measured value satisfies the NBCS 2026 requirement.</span>
              </div>
              <div class="list-card row between wrap gap-2">
                <span class="badge badge-fail">Does not meet rule</span>
                <span class="t-sm muted grow">Measured value violates the requirement; listed with an ISS-XXX code.</span>
              </div>
              <div class="list-card row between wrap gap-2">
                <span class="badge badge-warn">Check manually</span>
                <span class="t-sm muted grow">Requires architect confirmation or manual inspection.</span>
              </div>
              <div class="list-card row between wrap gap-2">
                <span class="badge badge-info">Missing data</span>
                <span class="t-sm muted grow">Not modeled in Archicad or requires manual specification input. Never marked Pass.</span>
              </div>
              <div class="list-card row between wrap gap-2">
                <span class="badge badge-neutral">Not applicable</span>
                <span class="t-sm muted grow">Outside the building profile (e.g., high-rise rules on a low-rise building).</span>
              </div>
            </div>
          </div>

          <div class="card">
            <h2 class="section-title">NBCS 2026 (SP 7) scope</h2>
            <p class="card-desc">
              All 86 active rules cover NBCS 2026 Parts C (Structural), D (Building Services), E (Plumbing &amp; Solid Waste), and F (Fire &amp; Life Safety). Parts A and B contain administrative/material specifications rather than model geometry checks. Local development control rules (setbacks, FAR, road width, turning radius) come from state DCRs / MoHUA MBBL.
            </p>
          </div>
        </div>
      `;
    },
  };
}
