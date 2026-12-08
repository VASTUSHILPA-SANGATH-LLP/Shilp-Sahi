#ifndef SHILP_SAHI_BIM_EXTRACTOR_HPP
#define SHILP_SAHI_BIM_EXTRACTOR_HPP

#include <string>

namespace BimExtractor {
    /**
     * Extract the currently open Archicad model in-memory using native ACAPI calls:
     * stories (normalized to GL = 0.0), classifications, GDL geometry/parameters,
     * zones, doors/windows/stairs, sanitary objects, and 2D text/label fallbacks.
     * Returns a JSON response envelope compatible with POST /api/checks/extract-bim.
     */
    std::string ExtractCurrentModelJson();
}

#endif
