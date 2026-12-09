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

namespace {

void CollectAllClassificationItems(GS::Array<API_Guid>& outItems)
{
    GS::Array<API_ClassificationSystem> systems;
    if (ACAPI_Classification_GetClassificationSystems(systems) != NoError) return;
    for (const auto& sys : systems) {
        GS::Array<API_ClassificationItem> roots;
        if (ACAPI_Classification_GetClassificationSystemRootItems(sys.guid, roots) == NoError) {
            for (const auto& item : roots) {
                outItems.Push(item.guid);
            }
        }
    }
}

API_Guid EnsureShilpSahiGroup()
{
    GS::Array<API_PropertyGroup> groups;
    if (ACAPI_Property_GetPropertyGroups(groups) == NoError) {
        for (const auto& g : groups) {
            if (g.name == "ShilpSahi") return g.guid;
        }
    }
    API_PropertyGroup grp{};
    grp.groupType = API_PropertyCustomGroupType;
    grp.name = "ShilpSahi";
    if (ACAPI_Property_CreatePropertyGroup(grp) == NoError) {
        return grp.guid;
    }
    return APINULLGuid;
}

API_Guid EnsurePropertyDef(
    const API_Guid& grpGuid,
    const GS::UniString& name,
    API_VariantType valType,
    const GS::Array<API_Guid>& availability)
{
    if (grpGuid == APINULLGuid) return APINULLGuid;
    GS::Array<API_PropertyDefinition> defs;
    if (ACAPI_Property_GetPropertyDefinitions(grpGuid, defs) == NoError) {
        for (const auto& d : defs) {
            if (d.name == name) return d.guid;
        }
    }
    API_PropertyDefinition def{};
    def.definitionType = API_PropertyCustomDefinitionType;
    def.groupGuid = grpGuid;
    def.name = name;
    def.collectionType = API_PropertySingleCollectionType;
    def.valueType = valType;
    def.measureType = API_PropertyDefaultMeasureType;
    def.canValueBeEditable = true;
    def.availability = availability;
    def.defaultValue.basicValue.variantStatus = API_VariantStatusNormal;
    def.defaultValue.basicValue.singleVariant.variant.type = valType;
    if (valType == API_PropertyBooleanValueType) {
        def.defaultValue.basicValue.singleVariant.variant.boolValue = false;
    } else if (valType == API_PropertyStringValueType) {
        def.defaultValue.basicValue.singleVariant.variant.uniStringValue = "";
    }
    if (ACAPI_Property_CreatePropertyDefinition(def) == NoError) {
        return def.guid;
    }
    return APINULLGuid;
}

std::string ExtractSection(const std::string& json, const std::string& key)
{
    const std::string pat = "\"" + key + "\":[";
    const size_t pos = json.find(pat);
    if (pos == std::string::npos) return "";
    size_t start = pos + pat.size();
    int depth = 1;
    size_t i = start;
    while (i < json.size() && depth > 0) {
        if (json[i] == '[') ++depth;
        else if (json[i] == ']') --depth;
        ++i;
    }
    return json.substr(start, (i > start ? i - start - 1 : 0));
}

bool SetBoolPropForSection(const std::string& sec, const API_Guid& defGuid, int& updatedCount)
{
    if (sec.empty() || defGuid == APINULLGuid) return false;
    size_t pos = 0;
    while (pos + 36 <= sec.size()) {
        if (LooksLikeUuid36(sec, pos)) {
            const API_Guid elemGuid = APIGuidFromString(sec.substr(pos, 36).c_str());
            const size_t objEnd = sec.find('}', pos + 36);
            const std::string slice = (objEnd != std::string::npos) ? sec.substr(pos, objEnd - pos) : sec.substr(pos);
            const bool val = (slice.find(":true") != std::string::npos || slice.find(": true") != std::string::npos);
            if (elemGuid != APINULLGuid) {
                API_Property prop{};
                prop.definition.guid = defGuid;
                prop.status = API_Property_HasValue;
                prop.value.variantStatus = API_VariantStatusNormal;
                prop.value.singleVariant.variant.type = API_PropertyBooleanValueType;
                prop.value.singleVariant.variant.boolValue = val;
                if (ACAPI_Element_SetProperty(elemGuid, prop) == NoError) {
                    ++updatedCount;
                }
            }
            pos += 36;
        } else {
            ++pos;
        }
    }
    return true;
}

} // namespace

std::string ArchicadActions::SaveElementTagsJson(const std::string& requestJson)
{
    int updated = 0;
    ACAPI_CallUndoableCommand(GS::UniString("Shilp Sahi: Save Element Confirmations"), [&]() -> GSErrCode {
        GS::Array<API_Guid> availability;
        CollectAllClassificationItems(availability);
        const API_Guid grpGuid = EnsureShilpSahiGroup();
        const API_Guid fireExitDef = EnsurePropertyDef(grpGuid, "ShilpSahi_IsFireExit", API_PropertyBooleanValueType, availability);
        const API_Guid parapetDef = EnsurePropertyDef(grpGuid, "ShilpSahi_IsParapet", API_PropertyBooleanValueType, availability);
        const API_Guid stairIdDef = EnsurePropertyDef(grpGuid, "ShilpSahi_StaircaseID", API_PropertyStringValueType, availability);

        SetBoolPropForSection(ExtractSection(requestJson, "exit_doors"), fireExitDef, updated);
        SetBoolPropForSection(ExtractSection(requestJson, "parapets"), parapetDef, updated);

        const std::string stairSec = ExtractSection(requestJson, "staircases");
        if (!stairSec.empty() && stairIdDef != APINULLGuid) {
            size_t pos = 0;
            while (pos + 36 <= stairSec.size()) {
                if (LooksLikeUuid36(stairSec, pos)) {
                    const API_Guid elemGuid = APIGuidFromString(stairSec.substr(pos, 36).c_str());
                    const size_t objEnd = stairSec.find('}', pos + 36);
                    const std::string slice = (objEnd != std::string::npos) ? stairSec.substr(pos, objEnd - pos) : stairSec.substr(pos);
                    std::string sid;
                    const size_t idPos = slice.find("\"staircase_id\":\"");
                    if (idPos != std::string::npos) {
                        const size_t vStart = idPos + 16;
                        const size_t vEnd = slice.find('"', vStart);
                        if (vEnd != std::string::npos) sid = slice.substr(vStart, vEnd - vStart);
                    }
                    if (elemGuid != APINULLGuid && !sid.empty()) {
                        API_Property prop{};
                        prop.definition.guid = stairIdDef;
                        prop.status = API_Property_HasValue;
                        prop.value.variantStatus = API_VariantStatusNormal;
                        prop.value.singleVariant.variant.type = API_PropertyStringValueType;
                        prop.value.singleVariant.variant.uniStringValue = GS::UniString(sid.c_str());
                        if (ACAPI_Element_SetProperty(elemGuid, prop) == NoError) {
                            ++updated;
                        }
                    }
                    pos += 36;
                } else {
                    ++pos;
                }
            }
        }
        return NoError;
    });

    std::ostringstream os;
    os << "{\"status\":200,\"is_base64\":false,\"body\":{\"saved\":true,\"updated\":" << updated << "}}";
    return os.str();
}
