#include "BimExtractor.hpp"
#include "BimGeometry.hpp"
#include "ACAPinc.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <queue>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct StoryInfo {
    short index = 0;
    double level_m = 0.0;
    double raw_level_m = 0.0;
    std::string name;
};

struct ElemSample {
    std::string guid;
    std::string element_id;
    std::string story;
    double value = 0.0;
    std::string unit;
};

std::string ToLower(std::string s)
{
    std::transform(s.begin(), s.end(), s.begin(), ::tolower);
    return s;
}

std::string JsonEscape(const std::string& s)
{
    std::string out;
    out.reserve(s.size() + 8);
    for (char c : s) {
        if (c == '"' || c == '\\') {
            out.push_back('\\');
            out.push_back(c);
        } else if (c == '\n') {
            out += "\\n";
        } else if (c == '\r') {
            out += "\\r";
        } else {
            out.push_back(c);
        }
    }
    return out;
}

double Round3(double v)
{
    return std::round(v * 1000.0) / 1000.0;
}

double Round2(double v)
{
    return std::round(v * 100.0) / 100.0;
}

std::string ElemInfoId(const API_Guid& g)
{
    GS::UniString infoStr;
    if (ACAPI_Element_GetElementInfoString(&g, &infoStr) == NoError && !infoStr.IsEmpty()) {
        return infoStr.ToCStr().Get();
    }
    return APIGuidToString(g).ToCStr().Get();
}

std::string SamplesJson(const std::vector<ElemSample>& items)
{
    std::ostringstream os;
    os << "[";
    for (size_t i = 0; i < items.size(); ++i) {
        if (i > 0) os << ",";
        os << "{"
           << "\"guid\":\"" << JsonEscape(items[i].guid) << "\","
           << "\"eid\":\"" << JsonEscape(items[i].element_id) << "\","
           << "\"element_id\":\"" << JsonEscape(items[i].element_id) << "\","
           << "\"story\":\"" << JsonEscape(items[i].story) << "\","
           << "\"val\":" << Round3(items[i].value) << ","
           << "\"value\":" << Round3(items[i].value) << ","
           << "\"unit\":\"" << JsonEscape(items[i].unit) << "\""
           << "}";
    }
    os << "]";
    return os.str();
}

void AppendParam(
    std::ostringstream& os,
    bool& first,
    const std::string& key,
    double val,
    const std::string& unit,
    const std::string& label,
    const std::string& howFound,
    const std::string& locLabel,
    const std::vector<ElemSample>& items = {},
    bool isEstimate = false)
{
    if (!first) os << ",";
    first = false;
    os << "\"" << JsonEscape(key) << "\":{"
       << "\"value\":" << Round3(val) << ","
       << "\"unit\":\"" << JsonEscape(unit) << "\","
       << "\"label\":\"" << JsonEscape(label) << "\","
       << "\"source\":\"Archicad Live BIM\","
       << "\"how_found\":\"" << JsonEscape(howFound) << "\","
       << "\"location_label\":\"" << JsonEscape(locLabel) << "\"";
    if (isEstimate) {
        os << ",\"is_estimate\":true";
    }
    if (!items.empty()) {
        os << ",\"items\":" << SamplesJson(items);
    }
    os << "}";
}

bool ExtractPolygonFromMemo(
    const API_Guid& g,
    std::vector<BimGeometry::Point2D>& polyOut,
    std::vector<std::vector<BimGeometry::Point2D>>& holesOut)
{
    polyOut.clear();
    holesOut.clear();
    API_ElementMemo memo{};
    if (ACAPI_Element_GetMemo(g, &memo, APIMemoMask_Polygon) != NoError) {
        return false;
    }
    bool ok = false;
    if (memo.coords != nullptr && memo.pends != nullptr && *memo.pends != nullptr && *memo.coords != nullptr) {
        const Int32 nPends = static_cast<Int32>(BMGetHandleSize(reinterpret_cast<GSHandle>(memo.pends)) / sizeof(Int32));
        if (nPends >= 1) {
            const Int32 nOuterEnd = (*memo.pends)[0];
            if (nOuterEnd >= 3) {
                polyOut.reserve(static_cast<size_t>(nOuterEnd));
                for (Int32 vi = 1; vi <= nOuterEnd; ++vi) {
                    const API_Coord& pt = (*memo.coords)[vi];
                    polyOut.push_back({ pt.x, pt.y });
                }
                Int32 prevEnd = nOuterEnd;
                for (Int32 hi = 1; hi < nPends; ++hi) {
                    const Int32 hEnd = (*memo.pends)[hi];
                    if (hEnd - prevEnd >= 3) {
                        std::vector<BimGeometry::Point2D> hole;
                        for (Int32 vi = prevEnd + 1; vi <= hEnd; ++vi) {
                            const API_Coord& pt = (*memo.coords)[vi];
                            hole.push_back({ pt.x, pt.y });
                        }
                        holesOut.push_back(std::move(hole));
                    }
                    prevEnd = hEnd;
                }
                ok = true;
            }
        }
    }
    ACAPI_DisposeElemMemoHdls(&memo);
    return ok;
}

struct ShilpSahiPropCache {
    API_Guid isFireExitDef = APINULLGuid;
    API_Guid staircaseIdDef = APINULLGuid;
    API_Guid isParapetDef = APINULLGuid;

    void Init() {
        GS::Array<API_PropertyGroup> groups;
        if (ACAPI_Property_GetPropertyGroups(groups) != NoError) return;
        API_Guid grpGuid = APINULLGuid;
        for (const auto& grp : groups) {
            if (grp.name == "ShilpSahi") {
                grpGuid = grp.guid;
                break;
            }
        }
        if (grpGuid == APINULLGuid) return;
        GS::Array<API_PropertyDefinition> defs;
        if (ACAPI_Property_GetPropertyDefinitions(grpGuid, defs) != NoError) return;
        for (const auto& d : defs) {
            if (d.name == "ShilpSahi_IsFireExit") isFireExitDef = d.guid;
            else if (d.name == "ShilpSahi_StaircaseID") staircaseIdDef = d.guid;
            else if (d.name == "ShilpSahi_IsParapet") isParapetDef = d.guid;
        }
    }

    bool TryGetBool(const API_Guid& elemGuid, const API_Guid& defGuid, bool& outVal) const {
        if (defGuid == APINULLGuid) return false;
        API_Property prop{};
        if (ACAPI_Element_GetPropertyValue(elemGuid, defGuid, prop) == NoError &&
            prop.status == API_Property_HasValue &&
            prop.value.variantStatus == API_VariantStatusNormal &&
            prop.value.singleVariant.variant.type == API_PropertyBooleanValueType) {
            outVal = prop.value.singleVariant.variant.boolValue;
            return true;
        }
        return false;
    }

    bool TryGetString(const API_Guid& elemGuid, const API_Guid& defGuid, std::string& outVal) const {
        if (defGuid == APINULLGuid) return false;
        API_Property prop{};
        if (ACAPI_Element_GetPropertyValue(elemGuid, defGuid, prop) == NoError &&
            prop.status == API_Property_HasValue &&
            prop.value.variantStatus == API_VariantStatusNormal &&
            prop.value.singleVariant.variant.type == API_PropertyStringValueType) {
            outVal = prop.value.singleVariant.variant.uniStringValue.ToCStr().Get();
            return !outVal.empty();
        }
        return false;
    }
};

struct DoorGeo {
    std::string guid;
    std::string eid;
    std::string story;
    short floorInd = 0;
    double width = 0.0;
    double height = 0.0;
    double cx = 0.0;
    double cy = 0.0;
    bool hasFireExitProp = false;
    bool fireExitPropVal = false;
};

std::vector<bool> FindExteriorExitsFloodFill(
    const std::vector<DoorGeo>& gfDoors,
    const std::vector<API_Box3D>& gfWallBoxes)
{
    std::vector<bool> isExit(gfDoors.size(), false);
    if (gfDoors.empty() || gfWallBoxes.empty()) {
        return isExit;
    }
    double minX = std::numeric_limits<double>::infinity(), maxX = -std::numeric_limits<double>::infinity();
    double minY = std::numeric_limits<double>::infinity(), maxY = -std::numeric_limits<double>::infinity();
    for (const auto& b : gfWallBoxes) {
        minX = std::min(minX, b.xMin);
        maxX = std::max(maxX, b.xMax);
        minY = std::min(minY, b.yMin);
        maxY = std::max(maxY, b.yMax);
    }
    const double cell = 0.30;
    const double pad = 1.5;
    minX -= pad; maxX += pad; minY -= pad; maxY += pad;
    const int nx = static_cast<int>(std::ceil((maxX - minX) / cell)) + 1;
    const int ny = static_cast<int>(std::ceil((maxY - minY) / cell)) + 1;
    if (nx <= 4 || ny <= 4 || nx > 1200 || ny > 1200) {
        return isExit;
    }
    std::vector<uint8_t> grid(static_cast<size_t>(nx) * ny, 0); // 0=empty, 1=wall/door, 2=outside air
    auto markBox = [&](double x0, double x1, double y0, double y1) {
        int ix0 = std::clamp(static_cast<int>(std::floor((x0 - minX) / cell)), 0, nx - 1);
        int ix1 = std::clamp(static_cast<int>(std::ceil((x1 - minX) / cell)), 0, nx - 1);
        int iy0 = std::clamp(static_cast<int>(std::floor((y0 - minY) / cell)), 0, ny - 1);
        int iy1 = std::clamp(static_cast<int>(std::ceil((y1 - minY) / cell)), 0, ny - 1);
        for (int iy = iy0; iy <= iy1; ++iy) {
            for (int ix = ix0; ix <= ix1; ++ix) {
                grid[static_cast<size_t>(iy) * nx + ix] = 1;
            }
        }
    };
    for (const auto& b : gfWallBoxes) {
        markBox(b.xMin, b.xMax, b.yMin, b.yMax);
    }
    // Seal doors across their actual opening width so wide (e.g. 2.0m) doors cannot leak
    for (const auto& d : gfDoors) {
        int ix = std::clamp(static_cast<int>(std::round((d.cx - minX) / cell)), 0, nx - 1);
        int iy = std::clamp(static_cast<int>(std::round((d.cy - minY) / cell)), 0, ny - 1);
        int halfSpan = std::max(1, static_cast<int>(std::ceil((d.width * 0.5) / cell)));
        for (int dy = -halfSpan; dy <= halfSpan; ++dy) {
            for (int dx = -halfSpan; dx <= halfSpan; ++dx) {
                int xx = std::clamp(ix + dx, 0, nx - 1);
                int yy = std::clamp(iy + dy, 0, ny - 1);
                if (grid[static_cast<size_t>(yy) * nx + xx] == 0) {
                    grid[static_cast<size_t>(yy) * nx + xx] = 3;
                }
            }
        }
    }
    std::queue<std::pair<int, int>> q;
    grid[0] = 2;
    q.push({ 0, 0 });
    while (!q.empty()) {
        auto [x, y] = q.front();
        q.pop();
        constexpr int dx[4] = { 1, -1, 0, 0 };
        constexpr int dy[4] = { 0, 0, 1, -1 };
        for (int k = 0; k < 4; ++k) {
            int xx = x + dx[k], yy = y + dy[k];
            if (xx >= 0 && xx < nx && yy >= 0 && yy < ny) {
                size_t idx = static_cast<size_t>(yy) * nx + xx;
                if (grid[idx] == 0) {
                    grid[idx] = 2;
                    q.push({ xx, yy });
                }
            }
        }
    }
    for (size_t di = 0; di < gfDoors.size(); ++di) {
        const auto& d = gfDoors[di];
        if (d.width < 0.75) continue;
        int cx = std::clamp(static_cast<int>(std::round((d.cx - minX) / cell)), 4, nx - 5);
        int cy = std::clamp(static_cast<int>(std::round((d.cy - minY) / cell)), 4, ny - 5);
        int reach = std::max(4, static_cast<int>(std::ceil((d.width * 0.5) / cell)) + 2);
        bool touchesOut = false;
        bool touchesIn = false;
        for (int oy = -reach; oy <= reach; ++oy) {
            for (int ox = -reach; ox <= reach; ++ox) {
                int xx = std::clamp(cx + ox, 0, nx - 1);
                int yy = std::clamp(cy + oy, 0, ny - 1);
                uint8_t v = grid[static_cast<size_t>(yy) * nx + xx];
                if (v == 2) touchesOut = true;
                else if (v == 0) touchesIn = true;
            }
        }
        if (touchesOut && touchesIn) isExit[di] = true;
    }
    return isExit;
}

double ReadProjectDatumGlAndNormalize(
    std::vector<StoryInfo>& out,
    std::map<short, std::string>& storyNames,
    std::map<short, double>& storyRawLevels)
{
    API_StoryInfo storyInfo{};
    if (ACAPI_ProjectSetting_GetStorySettings(&storyInfo) != NoError || storyInfo.data == nullptr) {
        return 0.0;
    }

    const short count = static_cast<short>(storyInfo.lastStory - storyInfo.firstStory + 1);
    double gl = 0.0;
    bool foundGl = false;

    for (short i = 0; i < count; ++i) {
        const API_StoryType& st = (*storyInfo.data)[i];
        StoryInfo info;
        info.index = st.index;
        info.raw_level_m = st.level;
        info.level_m = st.level;
        info.name = GS::UniString(st.uName).ToCStr().Get();

        std::string low = ToLower(info.name);
        const bool isUnderground = low.find("underground") != std::string::npos ||
                                 low.find("basement") != std::string::npos ||
                                 low.find("level -") != std::string::npos;
        if (!foundGl && !isUnderground &&
            (low.find("ground") != std::string::npos || low == "gf" ||
             low.find("plinth") != std::string::npos || st.index == 0)) {
            gl = st.level;
            foundGl = true;
        }
        storyNames[st.index] = info.name;
        storyRawLevels[st.index] = st.level;
        out.push_back(info);
    }

    std::sort(out.begin(), out.end(), [](const StoryInfo& a, const StoryInfo& b) {
        return a.raw_level_m < b.raw_level_m;
    });

    if (!foundGl && !out.empty()) {
        gl = out.front().level_m;
    }
    for (auto& s : out) {
        s.level_m = Round3(s.level_m - gl);
    }

    BMKillHandle(reinterpret_cast<GSHandle*>(&storyInfo.data));
    return gl;
}

} // namespace

std::string BimExtractor::ExtractCurrentModelJson()
{
    ShilpSahiPropCache propCache;
    propCache.Init();

    std::vector<StoryInfo> stories;
    std::map<short, std::string> storyNames;
    std::map<short, double> storyRawLevels;
    const double glOffset = ReadProjectDatumGlAndNormalize(stories, storyNames, storyRawLevels);

    int floorCount = 0;
    int basementCount = 0;
    double minFloorToFloor = 0.0;
    double minBasementF2F = 0.0;
    double maxHabitableTop = 0.0;
    std::map<short, std::string> storySuggestedRole;
    std::map<short, bool> isTerraceRoofStory;
    std::map<short, bool> isAnyRoofOrMumtyStory;

    for (size_t i = 0; i < stories.size(); ++i) {
        std::string low = ToLower(stories[i].name);
        const bool isNonBasSubgrade = low.find("foundation") != std::string::npos || low.find("footing") != std::string::npos ||
                                      low.find("substructure") != std::string::npos || low.find("road") != std::string::npos ||
                                      low.find("street") != std::string::npos || low.find("site") != std::string::npos ||
                                      low.find("ngl") != std::string::npos || low.find("natural ground") != std::string::npos ||
                                      low.find("datum") != std::string::npos;
        const bool isTemplate = low.find("template") != std::string::npos || low.find("extra") != std::string::npos ||
                                (stories[i].level_m < -0.5 && isNonBasSubgrade);
        const bool isMumty = low.find("mumty") != std::string::npos || low.find("headroom") != std::string::npos ||
                             low.find("lmr") != std::string::npos || low.find("oht") != std::string::npos ||
                             low.find("tank") != std::string::npos;
        const bool isTerrace = low.find("roof") != std::string::npos || low.find("terrace") != std::string::npos;
        const bool hasBasementName = low.find("basement") != std::string::npos || low.find("cellar") != std::string::npos ||
                                     low.find("level -") != std::string::npos || low.find("sub-level") != std::string::npos ||
                                     low.find("lower ground") != std::string::npos || low == "lgf" ||
                                     low == "b1" || low == "b2" || low == "b3";
        const bool isBas = !isTemplate && !isNonBasSubgrade && (hasBasementName || stories[i].level_m < -1.5);
        const bool isStilt = low.find("stilt") != std::string::npos || low.find("podium") != std::string::npos;
        const bool isRefuge = low.find("refuge") != std::string::npos;
        const bool isGl = !isBas && (low.find("ground") != std::string::npos || low == "gf" ||
                                     low.find("plinth") != std::string::npos || std::abs(stories[i].level_m) < 0.25);

        std::string role = "Habitable Floor";
        if (isTemplate) role = "Ignore / Template";
        else if (isBas) role = "Basement";
        else if (isMumty) role = "Mumty / LMR / OHT";
        else if (isTerrace) role = "Terrace / Roof";
        else if (isRefuge) role = "Refuge Floor";
        else if (isStilt) role = "Stilt / Podium Parking";
        else if (isGl) role = "Ground / Plinth Datum";
        storySuggestedRole[stories[i].index] = role;
        isTerraceRoofStory[stories[i].index] = isTerrace;
        isAnyRoofOrMumtyStory[stories[i].index] = isTerrace || isMumty || isTemplate;

        if (isBas) {
            ++basementCount;
            if (i + 1 < stories.size()) {
                const double diff = stories[i + 1].level_m - stories[i].level_m;
                if (diff > 1.5 && (minBasementF2F == 0.0 || diff < minBasementF2F)) {
                    minBasementF2F = diff;
                }
            }
        } else if (!isTerrace && !isMumty && !isTemplate) {
            ++floorCount;
            if (i + 1 < stories.size()) {
                maxHabitableTop = std::max(maxHabitableTop, stories[i + 1].level_m);
                const double diff = stories[i + 1].level_m - stories[i].level_m;
                if (diff > 1.5 && (minFloorToFloor == 0.0 || diff < minFloorToFloor)) {
                    minFloorToFloor = diff;
                }
            } else {
                maxHabitableTop = std::max(maxHabitableTop, stories[i].level_m + 3.0);
            }
        }
    }

    // --- 1. Slabs: thicknesses + max floor compartment polygon area (excluding roof/terrace slabs) ---
    GS::Array<API_Guid> slabGuids;
    ACAPI_Element_GetElemList(API_SlabID, &slabGuids);
    std::vector<double> slabThicks;
    double maxFloorArea = 0.0;
    for (const auto& g : slabGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            if (elem.slab.thickness >= 0.08 && elem.slab.thickness <= 0.45) {
                slabThicks.push_back(elem.slab.thickness);
            }
            if (isAnyRoofOrMumtyStory[elem.header.floorInd]) {
                continue;
            }
            double area = 0.0;
            std::vector<BimGeometry::Point2D> poly;
            std::vector<std::vector<BimGeometry::Point2D>> holes;
            if (ExtractPolygonFromMemo(g, poly, holes)) {
                area = BimGeometry::ComputePolygonAreaSqm(poly, holes);
            } else {
                API_Box3D box{};
                if (ACAPI_Element_CalcBounds(&elem.header, &box) == NoError) {
                    area = (box.xMax - box.xMin) * (box.yMax - box.yMin);
                }
            }
            if (area > 4.0 && area > maxFloorArea) {
                maxFloorArea = area;
            }
        }
    }
    double typicalSlab = 0.20;
    bool slabDefaulted = true;
    if (!slabThicks.empty()) {
        std::sort(slabThicks.begin(), slabThicks.end());
        typicalSlab = slabThicks[slabThicks.size() / 2];
        slabDefaulted = false;
    }

    // --- 2. Doors: clear widths, heights, & flood-fill exterior exits ---
    GS::Array<API_Guid> doorGuids;
    ACAPI_Element_GetElemList(API_DoorID, &doorGuids);
    double minDoorW = std::numeric_limits<double>::infinity();
    double minDoorH = std::numeric_limits<double>::infinity();
    std::string minDoorWLoc, minDoorHLoc;
    std::vector<ElemSample> doorWidthSamples, doorHeightSamples;
    std::vector<DoorGeo> gfDoors;
    short groundFloorInd = 0;
    for (const auto& s : stories) {
        if (std::abs(s.level_m) < 0.25) {
            groundFloorInd = s.index;
            break;
        }
    }

    int lowGlazingCount = 0;
    for (const auto& g : doorGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            const double w = elem.door.openingBase.width;
            const double h = elem.door.openingBase.height;
            const std::string gStr = APIGuidToString(g).ToCStr().Get();
            const std::string eid = ElemInfoId(g);
            const std::string stName = storyNames.count(elem.header.floorInd) ? storyNames[elem.header.floorInd] : "";
            bool hasProp = false;
            bool propVal = false;
            hasProp = propCache.TryGetBool(g, propCache.isFireExitDef, propVal);

            API_Box3D dbox{};
            if ((elem.header.floorInd == groundFloorInd || (hasProp && propVal)) &&
                ACAPI_Element_CalcBounds(&elem.header, &dbox) == NoError) {
                gfDoors.push_back({ gStr, eid, stName, elem.header.floorInd, w, h,
                                    (dbox.xMin + dbox.xMax) * 0.5, (dbox.yMin + dbox.yMax) * 0.5,
                                    hasProp, propVal });
            }
            if (w > 0.2) {
                doorWidthSamples.push_back({ gStr, eid, stName, w, "m" });
                if (w < minDoorW) {
                    minDoorW = w;
                    minDoorWLoc = eid + (stName.empty() ? "" : " · " + stName);
                }
            }
            if (h > 0.5) {
                doorHeightSamples.push_back({ gStr, eid, stName, h, "m" });
                if (h < minDoorH) {
                    minDoorH = h;
                    minDoorHLoc = eid + (stName.empty() ? "" : " · " + stName);
                }
            }
        }
    }

    // --- 3. Windows: head height + per-room 2D positions + low glazing check ---
    GS::Array<API_Guid> winGuids;
    ACAPI_Element_GetElemList(API_WindowID, &winGuids);
    double minWinHead = std::numeric_limits<double>::infinity();
    std::string minWinLoc;
    std::vector<ElemSample> winSamples;
    std::vector<BimGeometry::WindowOpening2D> win2Ds;
    for (const auto& g : winGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            API_Box3D box{};
            double headH = elem.window.openingBase.height;
            double cx = 0.0, cy = 0.0;
            bool gotBox = (ACAPI_Element_CalcBounds(&elem.header, &box) == NoError);
            if (gotBox) {
                const double baseStoryZ = storyRawLevels.count(elem.header.floorInd) ? storyRawLevels[elem.header.floorInd] : glOffset;
                const double relHead = box.zMax - baseStoryZ;
                const double relSill = box.zMin - baseStoryZ;
                if (relHead > 0.5 && relHead < 6.0) headH = relHead;
                if (relSill >= -0.05 && relSill < 1.50) ++lowGlazingCount;
                cx = (box.xMin + box.xMax) * 0.5;
                cy = (box.yMin + box.yMax) * 0.5;
            }
            const std::string gStr = APIGuidToString(g).ToCStr().Get();
            const std::string eid = ElemInfoId(g);
            const std::string stName = storyNames.count(elem.header.floorInd) ? storyNames[elem.header.floorInd] : "";
            winSamples.push_back({ gStr, eid, stName, headH, "m" });
            if (gotBox) {
                win2Ds.push_back({ gStr, eid, elem.header.floorInd, { cx, cy }, headH });
            }
            if (headH > 0.5 && headH < minWinHead) {
                minWinHead = headH;
                minWinLoc = eid + (stName.empty() ? "" : " · " + stName);
            }
        }
    }

    // --- 4. Stairs: flight width, riser height, tread depth, and XY footprint grouping ---
    GS::Array<API_Guid> stairGuids;
    ACAPI_Element_GetElemList(API_StairID, &stairGuids);
    double minStairW = std::numeric_limits<double>::infinity();
    double maxRiserH = 0.0;
    double minTreadD = std::numeric_limits<double>::infinity();
    std::string stairWLoc, stairRLoc, stairTLoc;
    std::vector<ElemSample> stairWSamples;
    std::vector<BimGeometry::StairElementInfo> stairInfos;
    for (const auto& g : stairGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            const std::string gStr = APIGuidToString(g).ToCStr().Get();
            const std::string eid = ElemInfoId(g);
            const std::string stName = storyNames.count(elem.header.floorInd) ? storyNames[elem.header.floorInd] : "";
            const std::string loc = eid + (stName.empty() ? "" : " · " + stName);
            std::string explicitStairId;
            propCache.TryGetString(g, propCache.staircaseIdDef, explicitStairId);

            API_Box3D sbox{};
            BimGeometry::Box2D b2{};
            if (ACAPI_Element_CalcBounds(&elem.header, &sbox) == NoError) {
                b2 = { sbox.xMin, sbox.yMin, sbox.xMax, sbox.yMax };
            }
            const std::string lowEid = ToLower(eid);
            const bool isServiceStair = (lowEid.find("service") != std::string::npos || lowEid.find("plant") != std::string::npos);
            stairInfos.push_back({ gStr, eid, elem.header.floorInd, stName, b2,
                                   elem.stair.flightWidth, elem.stair.riserHeight, elem.stair.treadDepth,
                                   explicitStairId, !isServiceStair });

            if (elem.stair.flightWidth > 0.3) {
                stairWSamples.push_back({ gStr, eid, stName, elem.stair.flightWidth, "m" });
                if (elem.stair.flightWidth < minStairW) {
                    minStairW = elem.stair.flightWidth;
                    stairWLoc = loc;
                }
            }
            if (elem.stair.riserHeight > 0.05 && elem.stair.riserHeight > maxRiserH) {
                maxRiserH = elem.stair.riserHeight;
                stairRLoc = loc;
            }
            if (elem.stair.treadDepth > 0.1 && elem.stair.treadDepth < minTreadD) {
                minTreadD = elem.stair.treadDepth;
                stairTLoc = loc;
            }
        }
    }
    const std::vector<BimGeometry::StaircaseGroup> stairGroups = BimGeometry::GroupStaircasesByFootprint(stairInfos);
    const int groupedStairCount = BimGeometry::CountEscapeStaircases(stairGroups);

    // --- 5. Zones: room areas, dimensions, corridors, ceiling heights, per-room daylight ---
    struct CorridorCandidate {
        std::string guid;
        std::string eid;
        std::string story;
        double widthM = 0.0;
        bool isSliver = false;
        bool isHall = false;
        bool preselected = false;
    };
    std::vector<CorridorCandidate> corridorCandidates;
    std::vector<ElemSample> corridorSamples;
    std::vector<BimGeometry::RoomZone2D> habRooms;

    GS::Array<API_Guid> zoneGuids;
    ACAPI_Element_GetElemList(API_ZoneID, &zoneGuids);
    double minRoomArea = std::numeric_limits<double>::infinity();
    double minRoomWidth = std::numeric_limits<double>::infinity();
    double minCorridorW = std::numeric_limits<double>::infinity();
    double minHabCeilH = std::numeric_limits<double>::infinity();
    std::string smallestRoomName = "N/A";
    std::string corrLoc, ceilLoc;
    bool hasWideRoom7m = false;
    bool hasUtilityRoomZone = false;
    bool hasCommercialKitchenZone = false;

    for (const auto& g : zoneGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            std::string rName = GS::UniString(elem.zone.roomName).ToCStr().Get();
            std::string low = ToLower(rName);
            const std::string gStr = APIGuidToString(g).ToCStr().Get();
            const std::string stName = storyNames.count(elem.header.floorInd) ? storyNames[elem.header.floorInd] : "";
            API_Box3D box{};
            if (ACAPI_Element_CalcBounds(&elem.header, &box) != NoError) continue;
            const double dx = std::abs(box.xMax - box.xMin);
            const double dy = std::abs(box.yMax - box.yMin);
            const double shortSide = std::min(dx, dy);
            const double longSide = std::max(dx, dy);
            const double area = dx * dy;

            if (low.find("electrical") != std::string::npos || low.find("ups") != std::string::npos ||
                low.find("server") != std::string::npos || low.find("lmr") != std::string::npos ||
                low.find("battery") != std::string::npos) {
                hasUtilityRoomZone = true;
            }
            if (low.find("commercial kitchen") != std::string::npos || low.find("cafeteria") != std::string::npos) {
                hasCommercialKitchenZone = true;
            }

            const bool hasCorrKeyword = low.find("corridor") != std::string::npos || low.find("passage") != std::string::npos || low.find("lobby") != std::string::npos;
            const bool isHallOnly = !hasCorrKeyword && (low.find("hall") != std::string::npos);
            const bool isCorr = hasCorrKeyword || isHallOnly;
            const bool isService = low.find("toilet") != std::string::npos || low.find("wc") != std::string::npos || low.find("bath") != std::string::npos || low.find("shaft") != std::string::npos || low.find("store") != std::string::npos || low.find("lift") != std::string::npos;

            std::vector<BimGeometry::Point2D> zPoly;
            std::vector<std::vector<BimGeometry::Point2D>> zHoles;
            const bool gotPoly = ExtractPolygonFromMemo(g, zPoly, zHoles);

            if (isCorr) {
                double corrW = shortSide;
                if (gotPoly) {
                    const double polyW = BimGeometry::ComputePolygonClearWidthM(zPoly, zHoles);
                    if (polyW > 0.05) {
                        corrW = polyW;
                    }
                }
                const bool isSliver = (corrW < 0.50);
                const bool preselect = hasCorrKeyword && !isSliver;
                const std::string cEid = rName.empty() ? ElemInfoId(g) : rName;
                corridorCandidates.push_back({ gStr, cEid, stName, corrW, isSliver, isHallOnly, preselect });
                if (preselect) {
                    corridorSamples.push_back({ gStr, cEid, stName, corrW, "m" });
                }
                if (preselect && corrW > 0.05 && corrW < minCorridorW) {
                    minCorridorW = corrW;
                    corrLoc = rName;
                }
            } else if (!isCorr && !isService && area > 2.0) {
                if (gotPoly) {
                    habRooms.push_back({ gStr, rName.empty() ? ElemInfoId(g) : rName, elem.header.floorInd, zPoly });
                }
                if (longSide >= 7.0) {
                    hasWideRoom7m = true;
                }
                if (area < minRoomArea) {
                    minRoomArea = area;
                    smallestRoomName = rName.empty() ? ElemInfoId(g) : rName;
                }
                if (shortSide > 0.5 && shortSide < minRoomWidth) {
                    minRoomWidth = shortSide;
                }
                if (elem.zone.roomHeight > 1.5 && elem.zone.roomHeight < minHabCeilH) {
                    minHabCeilH = elem.zone.roomHeight;
                    ceilLoc = rName;
                }
            }
        }
    }
    const BimGeometry::DaylightResult dlResult = BimGeometry::ComputeUnilateralDaylightRatio(habRooms, win2Ds);

    // --- 5b. 2D Text & Label Fallback (for corridors/rooms/lifts when Zones omitted) ---
    for (API_ElemTypeID tid : { API_TextID, API_LabelID }) {
        GS::Array<API_Guid> tGuids;
        if (ACAPI_Element_GetElemList(tid, &tGuids) == NoError) {
            for (const auto& g : tGuids) {
                API_ElementMemo memo{};
                if (ACAPI_Element_GetMemo(g, &memo, APIMemoMask_TextContent) == NoError) {
                    std::string rawText;
#if defined(AC_MAJOR_VERSION) && AC_MAJOR_VERSION <= 27
                    if (memo.textContent != nullptr && *memo.textContent != nullptr) {
                        rawText = *memo.textContent;
                    }
#else
                    if (memo.textContent != nullptr && !memo.textContent->IsEmpty()) {
                        rawText = memo.textContent->ToCStr().Get();
                    }
#endif
                    if (!rawText.empty()) {
                        std::string txt = ToLower(rawText);
                        // Parse "<num> WIDE PASSAGE/CORRIDOR"
                        if (txt.find("passage") != std::string::npos || txt.find("corridor") != std::string::npos) {
                            double num = 0.0;
                            std::istringstream iss(txt);
                            if (iss >> num && num > 0.0) {
                                double wM = num > 100.0 ? num / 1000.0 : num;
                                if (wM >= 0.6 && wM <= 6.0 && wM < minCorridorW) {
                                    minCorridorW = wM;
                                    corrLoc = rawText;
                                }
                            }
                        }
                    }
                    ACAPI_DisposeElemMemoHdls(&memo);
                }
            }
        }
    }

    // --- 6. Objects: sanitary fixtures + lifts via Classification/LibPart name ---
    struct LiftCandidate {
        std::string guid;
        std::string eid;
        std::string story;
        bool preselected = true;
    };
    std::vector<LiftCandidate> liftCandidates;

    GS::Array<API_Guid> objGuids;
    ACAPI_Element_GetElemList(API_ObjectID, &objGuids);
    int wcCount = 0, urinalCount = 0, basinCount = 0, kitchenSinkCount = 0, cleanersSinkCount = 0, bathingCount = 0, drinkingCount = 0, liftCount = 0, firemanLiftCount = 0;
    for (const auto& g : objGuids) {
        API_Element elem{};
        elem.header.guid = g;
        if (ACAPI_Element_Get(&elem) == NoError) {
            API_LibPart lp{};
            lp.index = elem.object.libInd;
            std::string lpName;
            if (ACAPI_LibraryPart_Get(&lp) == NoError) {
                lpName = std::string(GS::UniString(lp.docu_UName).ToCStr().Get()) + " " +
                         std::string(GS::UniString(lp.file_UName).ToCStr().Get());
                if (lp.location != nullptr) {
                    delete lp.location;
                }
            }
            const std::string eid = ElemInfoId(g);
            const std::string low = ToLower(lpName + " " + eid);
            if (low.find("wc") != std::string::npos || low.find("water closet") != std::string::npos || low.find("toilet") != std::string::npos || low.find("commode") != std::string::npos) {
                ++wcCount;
            } else if (low.find("urinal") != std::string::npos) {
                ++urinalCount;
            } else if ((low.find("cleaner") != std::string::npos || low.find("janitor") != std::string::npos) && low.find("sink") != std::string::npos) {
                ++cleanersSinkCount;
            } else if (low.find("kitchen") != std::string::npos && low.find("sink") != std::string::npos) {
                ++kitchenSinkCount;
            } else if (low.find("basin") != std::string::npos || low.find("lavatory") != std::string::npos || low.find("vanity") != std::string::npos || low.find("handwash") != std::string::npos || low.find("sink") != std::string::npos) {
                ++basinCount;
            } else if (low.find("shower") != std::string::npos || low.find("bathtub") != std::string::npos ||
                       (low.find("bath") != std::string::npos && low.find("cabinet") == std::string::npos &&
                        low.find("accessory") == std::string::npos && low.find("mirror") == std::string::npos &&
                        low.find("mat") == std::string::npos)) {
                ++bathingCount;
            } else if ((low.find("drinking") != std::string::npos || low.find("water cooler") != std::string::npos || low.find("fountain") != std::string::npos) &&
                       low.find("tank") == std::string::npos && low.find("decorative") == std::string::npos) {
                ++drinkingCount;
            } else if (low.find("lift") != std::string::npos || low.find("elevator") != std::string::npos) {
                ++liftCount;
                const bool isFireLift = (low.find("fire") != std::string::npos);
                if (isFireLift) ++firemanLiftCount;
                const std::string stName = storyNames.count(elem.header.floorInd) ? storyNames[elem.header.floorInd] : "";
                liftCandidates.push_back({ APIGuidToString(g).ToCStr().Get(), eid, stName, isFireLift });
            }
        }
    }
    const bool fixturesModeled = (wcCount + urinalCount + basinCount + kitchenSinkCount + cleanersSinkCount + bathingCount + drinkingCount) > 0;

    // --- 7. Walls / Roofs: Building height, block length, Terrace/Roof parapets & GF flood-fill walls ---
    struct ParapetCandidate {
        std::string guid;
        std::string eid;
        std::string story;
        double height = 0.0;
        double thickness = 0.0;
        double slenderness = 0.0;
        bool preselected = false;
    };
    std::vector<ParapetCandidate> parapetCandidates;

    GS::Array<API_Guid> wallGuids;
    ACAPI_Element_GetElemList(API_WallID, &wallGuids);
    double maxZRel = maxHabitableTop;
    double minParapetThick = std::numeric_limits<double>::infinity();
    double maxParapetH = 0.0;
    double maxParapetSlenderness = 0.0;
    std::vector<BimGeometry::Box2D> structuralWallBoxes;
    std::vector<API_Box3D> gfWallBoxes;
    for (const auto& g : wallGuids) {
        API_Element wallElem{};
        wallElem.header.guid = g;
        bool gotWall = (ACAPI_Element_Get(&wallElem) == NoError);
        API_Elem_Head head{};
        head.guid = g;
        API_Box3D box{};
        if (ACAPI_Element_CalcBounds(&head, &box) == NoError) {
            const double wh = box.zMax - box.zMin;
            const double relTop = box.zMax - glOffset;
            if (relTop > 0.5 && relTop < 400.0 && relTop > maxZRel) maxZRel = Round3(relTop);
            if (wh > 1.5) {
                structuralWallBoxes.push_back({ box.xMin, box.yMin, box.xMax, box.yMax });
                if (gotWall && wallElem.header.floorInd == groundFloorInd) {
                    gfWallBoxes.push_back(box);
                }
            } else if (gotWall && wh >= 0.45 && wh <= 1.5 && wallElem.wall.thickness >= 0.07 && wallElem.wall.thickness <= 0.60) {
                bool propParapet = false;
                const bool hasProp = propCache.TryGetBool(g, propCache.isParapetDef, propParapet);
                const bool onTerrace = isTerraceRoofStory[wallElem.header.floorInd];
                const bool isConfirmedOrTerrace = hasProp ? propParapet : onTerrace;
                const std::string gStr = APIGuidToString(g).ToCStr().Get();
                const std::string eid = ElemInfoId(g);
                const std::string stName = storyNames.count(wallElem.header.floorInd) ? storyNames[wallElem.header.floorInd] : "";
                const double slend = wh / wallElem.wall.thickness;
                parapetCandidates.push_back({ gStr, eid, stName, wh, wallElem.wall.thickness, slend, isConfirmedOrTerrace });
                if (isConfirmedOrTerrace) {
                    minParapetThick = std::min(minParapetThick, wallElem.wall.thickness);
                    maxParapetH = std::max(maxParapetH, wh);
                    maxParapetSlenderness = std::max(maxParapetSlenderness, slend);
                }
            }
        }
    }

    struct ExitDoorCandidate {
        std::string guid;
        std::string eid;
        std::string story;
        double width = 0.0;
        double height = 0.0;
        bool preselected = false;
    };
    std::vector<ExitDoorCandidate> exitDoorCandidates;
    const std::vector<bool> gfIsExit = FindExteriorExitsFloodFill(gfDoors, gfWallBoxes);
    int exteriorExitCount = 0;
    std::vector<ElemSample> extDoorWidthSamples, extDoorHeightSamples;
    double minExtDoorW = std::numeric_limits<double>::infinity();
    double minExtDoorH = std::numeric_limits<double>::infinity();
    std::string minExtDoorWLoc, minExtDoorHLoc;
    for (size_t di = 0; di < gfDoors.size(); ++di) {
        const auto& d = gfDoors[di];
        std::string eidLow = ToLower(d.eid);
        const bool taggedExit = eidLow.find("exit") != std::string::npos || eidLow.find("fire") != std::string::npos;
        const bool autoCandidate = (gfIsExit[di] && d.width >= 0.90 && d.height >= 1.90) || taggedExit;
        const bool isExit = d.hasFireExitProp ? d.fireExitPropVal : autoCandidate;
        if (gfIsExit[di] || taggedExit || d.hasFireExitProp) {
            exitDoorCandidates.push_back({ d.guid, d.eid, d.story, d.width, d.height, isExit });
        }
        if (isExit) {
            ++exteriorExitCount;
            const std::string loc = d.eid + (d.story.empty() ? "" : " · " + d.story);
            extDoorWidthSamples.push_back({ d.guid, d.eid, d.story, d.width, "m" });
            extDoorHeightSamples.push_back({ d.guid, d.eid, d.story, d.height, "m" });
            if (d.width < minExtDoorW) { minExtDoorW = d.width; minExtDoorWLoc = loc; }
            if (d.height < minExtDoorH) { minExtDoorH = d.height; minExtDoorHLoc = loc; }
        }
    }
    if (!extDoorWidthSamples.empty()) {
        doorWidthSamples = std::move(extDoorWidthSamples);
        minDoorW = minExtDoorW;
        minDoorWLoc = minExtDoorWLoc;
    }
    if (!extDoorHeightSamples.empty()) {
        doorHeightSamples = std::move(extDoorHeightSamples);
        minDoorH = minExtDoorH;
        minDoorHLoc = minExtDoorHLoc;
    }
    GS::Array<API_Guid> roofGuids;
    ACAPI_Element_GetElemList(API_RoofID, &roofGuids);
    for (const auto& g : roofGuids) {
        API_Elem_Head head{};
        head.guid = g;
        API_Box3D box{};
        if (ACAPI_Element_CalcBounds(&head, &box) == NoError) {
            const double relTop = box.zMax - glOffset;
            if (relTop > 0.5 && relTop < 400.0 && relTop > maxZRel) maxZRel = Round3(relTop);
        }
    }
    double blockLength = BimGeometry::ComputeMaxBlockLengthM(structuralWallBoxes);

    std::string projName = "Archicad Live BIM";
    API_ProjectInfo projInfo{};
    if (ACAPI_ProjectOperation_Project(&projInfo) == NoError &&
        projInfo.projectName != nullptr && !projInfo.projectName->IsEmpty()) {
        projName = projInfo.projectName->ToCStr().Get();
    }

    // Build canonical parameters JSON
    std::ostringstream pOs;
    pOs << "{";
    bool first = true;
    AppendParam(pOs, first, "building_height_m", maxZRel, "m", "Building Height", "Max structural Z relative to GL=0 across walls & roofs", "Model Envelope");
    AppendParam(pOs, first, "floor_count", floorCount, "count", "Above-Ground Storeys", "Habitable above-ground stories from Archicad Story Settings", "Story Settings");
    AppendParam(pOs, first, "basement_count", basementCount, "count", "Basement Storeys", "Below-ground stories (level < -0.5 m or Basement)", "Story Settings");
    if (minFloorToFloor > 0.0) {
        AppendParam(pOs, first, "floor_to_floor_height_m", minFloorToFloor, "m", "Floor-to-Floor Height", "Minimum story spacing across habitable stories", "Story Settings");
        AppendParam(pOs, first, "exit_passage_clear_height_m", std::max(0.0, minFloorToFloor - typicalSlab), "m", "Exit Passageway Clear Height", slabDefaulted ? "Floor-to-floor minus 0.20m default slab (verify below beams/ducts)." : "Floor-to-floor minus slab (verify below beams/ducts).", "Story Settings & Slabs", {}, true);
    }
    if (minBasementF2F > 0.0) {
        AppendParam(pOs, first, "basement_clear_height_m", std::max(0.0, minBasementF2F - typicalSlab), "m", "Basement Clear Ceiling Height", slabDefaulted ? "Basement floor-to-floor minus 0.20m default slab (verify below beams/ducts)." : "Floor-to-floor minus slab (verify below beams/ducts).", "Basement Stories", {}, true);
    }
    if (maxFloorArea > 0.0) {
        AppendParam(pOs, first, "max_compartment_area_sqm", maxFloorArea, "sqm", "Max Floor Plate Area", "Largest habitable/basement structural slab polygon area (excluding roof/terrace)", "Slabs", {}, true);
    }
    if (blockLength > 0.0) {
        AppendParam(pOs, first, "building_max_length_m", blockLength, "m", "Continuous Building Length", "Estimated by wall grouping (verify expansion joints).", "Building Footprint", {}, true);
    }
    if (std::isfinite(minDoorW) && !exitDoorCandidates.empty()) {
        AppendParam(pOs, first, "exit_door_min_width_m", minDoorW, "m", "Minimum Exit Doorway Width", "Smallest confirmed/candidate fire exit doorway width (>= 0.90m)", minDoorWLoc, doorWidthSamples);
    }
    if (std::isfinite(minDoorH) && !exitDoorCandidates.empty()) {
        AppendParam(pOs, first, "exit_door_min_height_m", minDoorH, "m", "Minimum Exit Doorway Height", "Smallest confirmed/candidate fire exit doorway height (>= 1.90m)", minDoorHLoc, doorHeightSamples);
    }
    if (exteriorExitCount > 0 || !exitDoorCandidates.empty()) {
        AppendParam(pOs, first, "exit_count", exteriorExitCount, "count", "Exterior Ground-Floor Exits", "Confirmed/candidate exterior fire exit doors (>= 0.90m x 1.90m)", "Ground Floor Exits");
    }
    if (std::isfinite(minWinHead)) {
        AppendParam(pOs, first, "window_head_height_m", minWinHead, "m", "Window Head Height", "Minimum window head height above story floor", minWinLoc, winSamples);
    }
    if (dlResult.found) {
        AppendParam(pOs, first, "unilateral_daylight_depth_ratio", dlResult.maxRatio, "ratio", "Unilateral Daylighting Depth Ratio", "Per-room perpendicular depth from window wall divided by own window head height", dlResult.worstRoomName);
    }
    if (std::isfinite(minParapetThick)) {
        AppendParam(pOs, first, "parapet_min_thickness_m", minParapetThick, "m", "Parapet Wall Thickness", "Minimum thickness of confirmed Terrace/Roof parapet walls (0.45m–1.5m)", "Roof / Terrace Parapets");
    }
    if (maxParapetH > 0.0) {
        AppendParam(pOs, first, "parapet_max_height_m", maxParapetH, "m", "Parapet Wall Height", "Maximum height of confirmed Terrace/Roof parapet walls", "Roof / Terrace Parapets");
    }
    if (maxParapetSlenderness > 0.0) {
        AppendParam(pOs, first, "parapet_max_slenderness", maxParapetSlenderness, "ratio", "Parapet Height-to-Thickness Ratio", "Max (height_i / thickness_i) per individual Terrace/Roof parapet wall", "Roof / Terrace Parapets");
    }
    AppendParam(pOs, first, "stair_count", static_cast<double>(groupedStairCount), "count", "Staircases", "Distinct escape staircases grouped by XY footprint overlap / StaircaseID", "Stairs");
    AppendParam(pOs, first, "fixtures_modeled", fixturesModeled ? 1.0 : 0.0, "bool", "Sanitary Fixtures Modeled", fixturesModeled ? "Sanitary objects detected in BIM" : "Zero sanitary objects detected in BIM", "BIM Objects");
    AppendParam(pOs, first, "bath_shower_count", bathingCount, "count", "Bathing Places / Showers", "Classified/named shower or bathtub objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "kitchen_sink_count", kitchenSinkCount, "count", "Kitchen Sinks", "Classified/named kitchen sink objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "cleaners_sink_count", cleanersSinkCount, "count", "Cleaner's Sinks", "Classified/named cleaner's/janitor sink objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "drinking_water_count", drinkingCount, "count", "Drinking Water Fountains", "Classified/named drinking water objects in BIM", "BIM Objects");
    if (std::isfinite(minStairW)) {
        AppendParam(pOs, first, "staircase_width_m", minStairW, "m", "Minimum Staircase Flight Width", "Minimum flightWidth from Archicad Stairs", stairWLoc, stairWSamples);
    }
    if (maxRiserH > 0.0) {
        AppendParam(pOs, first, "stair_riser_m", maxRiserH, "m", "Maximum Stair Riser Height", "Maximum riserHeight from Archicad Stairs", stairRLoc);
    }
    if (std::isfinite(minTreadD)) {
        AppendParam(pOs, first, "stair_tread_m", minTreadD, "m", "Minimum Stair Tread Depth", "Minimum treadDepth from Archicad Stairs", stairTLoc);
    }
    if (std::isfinite(minRoomArea)) {
        AppendParam(pOs, first, "habitable_room_min_area_sqm", minRoomArea, "sqm", "Smallest Habitable Room Area", "Minimum non-service Zone area", smallestRoomName);
    }
    if (std::isfinite(minRoomWidth)) {
        AppendParam(pOs, first, "habitable_room_min_width_m", minRoomWidth, "m", "Smallest Habitable Room Width", "Minimum short side across habitable Zones", smallestRoomName);
    }
    if (std::isfinite(minCorridorW)) {
        AppendParam(pOs, first, "corridor_width_m", minCorridorW, "m", "Minimum Corridor Width", "Minimum polygon clear width across confirmed corridor/passage Zones", corrLoc, corridorSamples);
    }
    if (std::isfinite(minHabCeilH)) {
        AppendParam(pOs, first, "habitable_room_ceiling_height_m", minHabCeilH, "m", "Habitable Ceiling Height", "Minimum roomHeight across habitable Zones", ceilLoc);
    }
    AppendParam(pOs, first, "wc_count", wcCount, "count", "Water Closets (WC)", "Classified/named WC objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "urinal_count", urinalCount, "count", "Urinals", "Classified/named urinal objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "wash_basin_count", basinCount, "count", "Wash Basins", "Classified/named basin/lavatory objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "lift_count", liftCount, "count", "Lifts / Elevators", "Classified/named lift objects in BIM", "BIM Objects");
    AppendParam(pOs, first, "firemans_lift_count", firemanLiftCount, "count", "Fireman's Lifts", "Lifts tagged fire/fireman in BIM (confirm in Step 2)", "BIM Objects");
    pOs << "}";

    std::ostringstream storiesOs;
    storiesOs << "[";
    for (size_t i = 0; i < stories.size(); ++i) {
        if (i > 0) storiesOs << ",";
        const auto& s = stories[i];
        storiesOs << "{"
                  << "\"index\":" << s.index << ","
                  << "\"name\":\"" << JsonEscape(s.name) << "\","
                  << "\"raw_level_m\":" << Round3(s.raw_level_m) << ","
                  << "\"level_m\":" << Round3(s.level_m) << ","
                  << "\"suggested_role\":\"" << JsonEscape(storySuggestedRole[s.index]) << "\""
                  << "}";
    }
    storiesOs << "]";

    std::ostringstream candOs;
    candOs << "{";
    candOs << "\"exit_doors\":[";
    for (size_t i = 0; i < exitDoorCandidates.size(); ++i) {
        if (i > 0) candOs << ",";
        const auto& c = exitDoorCandidates[i];
        candOs << "{\"guid\":\"" << JsonEscape(c.guid) << "\",\"eid\":\"" << JsonEscape(c.eid) << "\","
               << "\"story\":\"" << JsonEscape(c.story) << "\",\"width\":" << Round3(c.width) << ","
               << "\"height\":" << Round3(c.height) << ",\"preselected\":" << (c.preselected ? "true" : "false") << "}";
    }
    candOs << "],\"staircases\":[";
    for (size_t i = 0; i < stairGroups.size(); ++i) {
        if (i > 0) candOs << ",";
        const auto& g = stairGroups[i];
        candOs << "{\"staircase_id\":\"" << JsonEscape(g.staircaseId) << "\",\"min_flight_width\":" << Round3(g.minFlightWidth)
               << ",\"preselected\":" << (g.isEscape ? "true" : "false") << ",\"guids\":[";
        for (size_t j = 0; j < g.elements.size(); ++j) {
            if (j > 0) candOs << ",";
            candOs << "\"" << JsonEscape(g.elements[j].guid) << "\"";
        }
        candOs << "],\"stories\":[";
        for (size_t j = 0; j < g.elements.size(); ++j) {
            if (j > 0) candOs << ",";
            candOs << "\"" << JsonEscape(g.elements[j].storyName) << "\"";
        }
        candOs << "]}";
    }
    candOs << "],\"parapets\":[";
    for (size_t i = 0; i < parapetCandidates.size(); ++i) {
        if (i > 0) candOs << ",";
        const auto& p = parapetCandidates[i];
        candOs << "{\"guid\":\"" << JsonEscape(p.guid) << "\",\"eid\":\"" << JsonEscape(p.eid) << "\","
               << "\"story\":\"" << JsonEscape(p.story) << "\",\"height\":" << Round3(p.height) << ","
               << "\"thickness\":" << Round3(p.thickness) << ",\"slenderness\":" << Round3(p.slenderness)
               << ",\"preselected\":" << (p.preselected ? "true" : "false") << "}";
    }
    candOs << "],\"corridors\":[";
    for (size_t i = 0; i < corridorCandidates.size(); ++i) {
        if (i > 0) candOs << ",";
        const auto& c = corridorCandidates[i];
        candOs << "{\"guid\":\"" << JsonEscape(c.guid) << "\",\"eid\":\"" << JsonEscape(c.eid) << "\","
               << "\"story\":\"" << JsonEscape(c.story) << "\",\"width_m\":" << Round3(c.widthM) << ","
               << "\"is_sliver\":" << (c.isSliver ? "true" : "false") << ",\"is_hall\":" << (c.isHall ? "true" : "false")
               << ",\"preselected\":" << (c.preselected ? "true" : "false") << "}";
    }
    candOs << "],\"lifts\":[";
    for (size_t i = 0; i < liftCandidates.size(); ++i) {
        if (i > 0) candOs << ",";
        const auto& l = liftCandidates[i];
        candOs << "{\"guid\":\"" << JsonEscape(l.guid) << "\",\"eid\":\"" << JsonEscape(l.eid) << "\","
               << "\"story\":\"" << JsonEscape(l.story) << "\",\"preselected\":" << (l.preselected ? "true" : "false") << "}";
    }
    candOs << "]}";

    std::ostringstream os;
    os << "{"
       << "\"staging_id\":\"STG-AC29-NATIVE\","
       << "\"source\":\"archicad_native_acapi\","
       << "\"file_type\":\"archicad_bim\","
       << "\"project_name\":\"" << JsonEscape(projName) << "\","
       << "\"suggested_occupancy\":\"Residential\","
       << "\"selected_packs\":[\"national_nbc_2026\"],"
       << "\"building_profile\":{"
       << "\"occupancy\":\"Residential\",\"occupancy_code\":\"A\","
       << "\"height_m\":" << maxZRel << ",\"is_high_rise\":" << (maxZRel > 15.0 ? "true" : "false") << ","
       << "\"storeys\":" << floorCount << ",\"basement_count\":" << basementCount << ",\"population\":0"
       << "},"
       << "\"bim_summary\":{"
       << "\"story_count\":" << stories.size() << ","
       << "\"zone_count\":" << zoneGuids.GetSize() << ","
       << "\"stair_count\":" << groupedStairCount << ","
       << "\"raw_stair_elements\":" << stairGuids.GetSize() << ","
       << "\"total_door_count\":" << doorGuids.GetSize() << ","
       << "\"total_window_count\":" << winGuids.GetSize() << ","
       << "\"fixtures_modeled\":" << (fixturesModeled ? "true" : "false") << ","
       << "\"wc_count\":" << wcCount << ","
       << "\"urinal_count\":" << urinalCount << ","
       << "\"wash_basin_count\":" << basinCount << ","
       << "\"habitable_room_name\":\"" << JsonEscape(smallestRoomName) << "\""
       << "},"
       << "\"stories\":" << storiesOs.str() << ","
       << "\"candidates\":" << candOs.str() << ","
       << "\"feature_hints\":{"
       << "\"has_parapet_walls\":" << (!parapetCandidates.empty() ? "true" : "false") << ","
       << "\"has_low_glazing\":" << (lowGlazingCount > 0 ? "true" : "false") << ","
       << "\"has_wide_room_7m\":" << (hasWideRoom7m ? "true" : "false") << ","
       << "\"has_utility_room\":" << (hasUtilityRoomZone ? "true" : "false") << ","
       << "\"has_commercial_kitchen\":" << (hasCommercialKitchenZone ? "true" : "false") << ","
       << "\"has_stairs\":" << (groupedStairCount > 0 ? "true" : "false") << ","
       << "\"has_lifts\":" << (liftCount > 0 ? "true" : "false")
       << "},"
       << "\"parameters\":" << pOs.str()
       << "}";
    return os.str();
}
