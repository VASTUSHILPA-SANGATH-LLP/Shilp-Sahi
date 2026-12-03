export function createHelpView() {
  return {
    mount(root) {
      root.innerHTML = `
        <div class="grid-3">
          <div class="card">
            <h2 class="card-title">1. Launch &amp; Shutdown</h2>
            <p class="card-desc">
              Double-click <strong>Start.bat</strong> to open the local app at <code>http://localhost:8000</code>.
              Double-click <strong>Stop.bat</strong> when finished. Runs offline on your PC.
            </p>
          </div>
          <div class="card">
            <h2 class="card-title">2. Visual Table Policy</h2>
            <p class="card-desc">
              Table cells are never auto-parsed or guessed. Whenever a clause displays a <strong>Table</strong> or <strong>Figure</strong> badge, read exact values directly on the page image.
            </p>
          </div>
          <div class="card">
            <h2 class="card-title">3. Human Rule Approval</h2>
            <p class="card-desc">
              Clicking <strong>Create Rule from Clause</strong> creates a <strong>Draft</strong> rule with no numeric threshold. An architect must verify and approve every threshold before checking.
            </p>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">Source Viewer Highlight Legend</h2>
          <p class="card-desc" style="margin-bottom:10px;">
            The Source Viewer draws transparent, border-only outlines directly over the page image so drawings, dimensions, and table values remain unobscured.
          </p>
          <div class="overlay-legend" style="flex-wrap:wrap;gap:24px;margin-top:4px;">
            <span class="legend-item" style="gap:8px;"><i class="swatch swatch-clause" style="width:16px;height:16px;"></i>Solid Blue Border — Selected clause prose</span>
            <span class="legend-item" style="gap:8px;"><i class="swatch swatch-table" style="width:16px;height:16px;"></i>Dashed Orange Border — Detected table region</span>
            <span class="legend-item" style="gap:8px;"><i class="swatch swatch-figure" style="width:16px;height:16px;"></i>Dashed Green Border — Detected figure or diagram</span>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">Compliance Status Definitions &amp; Actions</h2>
          <div class="table-scroll-full" style="margin-top:10px;">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width:165px">Status</th>
                  <th style="width:42%">Meaning</th>
                  <th>Recommended Next Action</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><span class="badge badge-pass">Pass</span></td>
                  <td>Measured value meets the approved requirement with high extraction confidence.</td>
                  <td>No action required; included in Passed Checks sheet.</td>
                </tr>
                <tr>
                  <td><span class="badge badge-fail">Fail</span></td>
                  <td>Measured value violates the approved requirement with high extraction confidence.</td>
                  <td>Revise drawing/schedule or record a reasoned reviewer waiver.</td>
                </tr>
                <tr>
                  <td><span class="badge badge-warn">Review Required</span></td>
                  <td>Extraction confidence is below cutoff (such as beta vector PDFs) or relies on a table/figure image.</td>
                  <td>Inspect the source page image and drawing, then Accept or Override.</td>
                </tr>
                <tr>
                  <td><span class="badge badge-info">Insufficient Data</span></td>
                  <td>Required layer, room attribute, or spreadsheet field is missing from the uploaded input.</td>
                  <td>Fill the missing field in Excel or map the missing CAD layer and re-run.</td>
                </tr>
                <tr>
                  <td><span class="badge badge-neutral">Not Applicable</span></td>
                  <td>Building attributes (height, storeys, basement count, or occupancy) fall outside the rule condition.</td>
                  <td>Verify building height, basement count, and occupancy group.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">Known SP 7 2026 Scope Limitations</h2>
          <p class="card-desc">
            Per SP 7 2026 Foreword (p. 6), Floor Area Ratio (FAR/FSI), ground coverage, setbacks, vehicular parking counts,
            landscaping, and Part 3 minimum room sizes are outside SP 7 scope. In the <strong>Checklist</strong>, these items are tracked
            under <strong>Local Rules</strong> and <strong>Consultant Input</strong> so your firm enters local municipal (GDCR/DCR) limits explicitly.
          </p>
        </div>
      `;
    },
  };
}
