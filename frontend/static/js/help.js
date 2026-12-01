export function createHelpView() {
  return {
    mount(root) {
      root.innerHTML = `
        <div class="grid-3">
          <div class="card">
            <h2 class="card-title">1. Launch &amp; Shutdown</h2>
            <p class="card-desc">
              Double-click <strong>Start.bat</strong> to open the local app at <code>http://localhost:8000</code>.
              Double-click <strong>Stop.bat</strong> when finished. Runs 100% offline with zero terminal commands.
            </p>
          </div>
          <div class="card">
            <h2 class="card-title">2. Visual Table Policy</h2>
            <p class="card-desc">
              Table cells are never auto-parsed or used to invent numbers. When a clause shows a <strong>Table</strong> or <strong>Figure</strong> badge, read the exact figures directly on the rendered PDF page image.
            </p>
          </div>
          <div class="card">
            <h2 class="card-title">3. Human Rule Approval</h2>
            <p class="card-desc">
              Clicking <strong>Create Rule from Clause</strong> creates an unapproved <code>DRAFT</code> with an empty threshold. Every threshold must be verified and approved by an architect before checking.
            </p>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">Source Viewer Highlight Legend</h2>
          <p class="card-desc" style="margin-bottom:12px;">
            Overlays use border-only outlines with white-backed tags so drawings, dimensions, and table values stay completely readable underneath.
          </p>
          <div class="overlay-legend" style="flex-wrap:wrap;gap:18px;">
            <span class="legend-item"><i class="swatch swatch-clause"></i><strong>Solid Blue Border</strong> — Selected clause prose</span>
            <span class="legend-item"><i class="swatch swatch-table"></i><strong>Dashed Orange Border</strong> — Table region (read values on image)</span>
            <span class="legend-item"><i class="swatch swatch-figure"></i><strong>Dashed Green Border</strong> — Figure / diagram / image region</span>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">Compliance Statuses &amp; Known Scope</h2>
          <div class="table-scroll-full" style="margin-top:10px;">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width:180px">Status</th>
                  <th>Meaning</th>
                </tr>
              </thead>
              <tbody>
                <tr><td><span class="badge badge-pass">PASS</span></td><td>Measured value satisfies the approved threshold with high extraction confidence.</td></tr>
                <tr><td><span class="badge badge-fail">FAIL</span></td><td>Measured value violates the approved threshold with high extraction confidence.</td></tr>
                <tr><td><span class="badge badge-warn">REVIEW_REQUIRED</span></td><td>Low-confidence extraction (vector PDF beta, ambiguous CAD layer) or visual table check needing architect sign-off.</td></tr>
                <tr><td><span class="badge badge-info">INSUFFICIENT_DATA</span></td><td>Required drawing layer, room attribute, or schedule column is missing.</td></tr>
                <tr><td><span class="badge">NOT_APPLICABLE</span></td><td>Rule applicability filter (occupancy, height, storeys) does not apply to the building.</td></tr>
              </tbody>
            </table>
          </div>
          <p class="card-desc" style="margin-top:12px;">
            <strong>Known SP 7 2026 Scope Gap:</strong> Per Foreword (p. 6), FAR/FSI, ground coverage, setbacks, parking norms, landscape norms, and Part 3 habitable room dimensions are excluded from SP 7 2026 and are tracked under <code>LOCAL_RULES</code> / <code>CONSULTANT_INPUT</code> in the <strong>Checklist</strong>.
          </p>
        </div>
      `;
    },
  };
}
