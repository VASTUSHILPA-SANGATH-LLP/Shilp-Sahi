#ifndef SHILP_SAHI_ARCHICAD_ACTIONS_HPP
#define SHILP_SAHI_ARCHICAD_ACTIONS_HPP

#include <string>

namespace ArchicadActions {
    /**
     * Clear any existing Archicad selection and red highlight, select target GUIDs
     * (non-stacking), apply clean red highlight without ghosting, switch to the
     * target element's story if needed, and zoom to the selected elements.
     */
    std::string HighlightFromRequestJson(const std::string& requestJson);

    /**
     * Clear active Archicad selection and any persistent red element highlight.
     */
    std::string ClearSelectionAndHighlightJson();

    /**
     * Persist confirmed element tags (ShilpSahi_IsFireExit, ShilpSahi_StaircaseID,
     * ShilpSahi_IsParapet) into Archicad custom properties so future runs skip re-prompting.
     */
    std::string SaveElementTagsJson(const std::string& requestJson);
}

#endif
