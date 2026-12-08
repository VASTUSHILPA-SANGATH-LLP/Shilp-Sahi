#include "ArchicadActions.hpp"
#include "ACAPinc.h"

#include <sstream>
#include <string>
#include <vector>

namespace {

bool IsHexDigit(char c)
{
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
}

bool LooksLikeUuid36(const std::string& s, size_t pos)
{
    if (pos + 36 > s.size()) return false;
    for (size_t i = 0; i < 36; ++i) {
        const char c = s[pos + i];
        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (c != '-') return false;
        } else if (!IsHexDigit(c)) {
            return false;
        }
    }
    return true;
}

std::vector<API_Guid> ParseGuidArray(const std::string& json)
{
    std::vector<API_Guid> out;
    size_t pos = 0;
    while (pos + 36 <= json.size()) {
        if (LooksLikeUuid36(json, pos)) {
            std::string cand = json.substr(pos, 36);
            API_Guid guid = APIGuidFromString(cand.c_str());
            if (guid != APINULLGuid) {
                out.push_back(guid);
            }
            pos += 36;
        } else {
            ++pos;
        }
    }
    return out;
}

void ClearAllSelectionAndHighlight()
{
    ACAPI_Selection_DeselectAll();
    ACAPI_UserInput_ClearElementHighlight();
}

} // namespace

std::string ArchicadActions::HighlightFromRequestJson(const std::string& requestJson)
{
    // Always clear previous selection first so old selections never stack
    ClearAllSelectionAndHighlight();

    const std::vector<API_Guid> guids = ParseGuidArray(requestJson);
    if (guids.empty()) {
        return "{\"status\":200,\"is_base64\":false,\"body\":{\"method\":\"native_acapi\",\"highlighted\":false,\"deselected\":true,\"guids\":[],\"selected\":0}}";
    }

    // Switch to target element's story in Floor Plan view if on a different story
    API_Elem_Head head{};
    head.guid = guids.front();
    if (ACAPI_Element_GetHeader(&head) == NoError) {
        API_WindowInfo winInfo{};
        if (ACAPI_Window_GetCurrentWindow(&winInfo) == NoError && winInfo.typeID == APIWind_FloorPlanID) {
            API_StoryInfo storyInfo{};
            if (ACAPI_ProjectSetting_GetStorySettings(&storyInfo) == NoError) {
                if (storyInfo.actStory != head.floorInd) {
                    API_StoryCmdType cmd{};
                    cmd.action = APIStory_GoTo;
                    cmd.index = head.floorInd;
                    ACAPI_ProjectSetting_ChangeStorySettings(&cmd);
                }
                BMKillHandle(reinterpret_cast<GSHandle*>(&storyInfo.data));
            }
        }
    }

    GS::Array<API_Neig> neigs;
    GS::HashTable<API_Guid, API_RGBAColor> highlightColors;
    GS::Array<API_Guid> zoomGuids;
    const API_RGBAColor redHighlight{ 0.95, 0.12, 0.12, 1.0 };

    std::ostringstream guidArr;
    guidArr << "[";
    for (size_t i = 0; i < guids.size(); ++i) {
        const auto& g = guids[i];
        neigs.Push(API_Neig(g));
        highlightColors.Add(g, redHighlight);
        zoomGuids.Push(g);
        if (i > 0) guidArr << ",";
        guidArr << "\"" << APIGuidToString(g).ToCStr().Get() << "\"";
    }
    guidArr << "]";

    ACAPI_Selection_Select(neigs, true);
    ACAPI_UserInput_SetElementHighlight(highlightColors, false);
    ACAPI_View_ZoomToElements(&zoomGuids);
    ACAPI_View_Redraw();

    std::ostringstream os;
    os << "{\"status\":200,\"is_base64\":false,\"body\":{\"method\":\"native_acapi\","
       << "\"highlighted\":true,"
       << "\"guids\":" << guidArr.str() << ","
       << "\"selected\":" << guids.size() << ","
       << "\"message\":\"Selected " << guids.size() << " element(s) in Archicad.\""
       << "}}";
    return os.str();
}

std::string ArchicadActions::ClearSelectionAndHighlightJson()
{
    ClearAllSelectionAndHighlight();
    ACAPI_View_Redraw();
    return "{\"status\":200,\"is_base64\":false,\"body\":{\"cleared\":true,\"deselected\":true,\"message\":\"Cleared Archicad selection.\"}}";
}
