#include "Palette.hpp"
#include "ArchicadActions.hpp"
#include "BimExtractor.hpp"
#include "shilp_sahi_core.h"

#include <cstdlib>
#include <filesystem>
#include <string>

static const GS::Guid PALETTE_GUID("{8C4D5E2A-91B3-4F6E-A2C1-7D8E9F0B1234}");
GS::Ref<ShilpSahiPalette> ShilpSahiPalette::instance;

namespace {

constexpr short PALETTE_RES_ID = 32500;

std::string ResolveFrontendUrl()
{
    const unsigned short port = shilp_sahi_asset_port();
    if (port == 0) {
        return "about:blank";
    }
    return "http://127.0.0.1:" + std::to_string(port) + "/";
}

GSErrCode NotificationHandler(API_NotifyEventID notifID, Int32)
{
    if (notifID == APINotify_Quit) {
        ShilpSahiPalette::DestroyInstance();
    }
    return NoError;
}

} // namespace

void ShilpSahiPalette::Toggle()
{
    if (instance != nullptr && instance->IsVisible()) {
        instance->Hide();
    } else {
        if (instance == nullptr) {
            instance = new ShilpSahiPalette();
            ACAPI_KeepInMemory(true);
        }
        instance->Show();
        instance->BringToFront();
    }
}

void ShilpSahiPalette::DestroyInstance()
{
    instance = nullptr;
}

GSErrCode ShilpSahiPalette::PaletteControlCallBack(Int32, API_PaletteMessageID messageID, GS::IntPtr param)
{
    switch (messageID) {
        case APIPalMsg_OpenPalette:
            if (instance == nullptr) {
                instance = new ShilpSahiPalette();
                ACAPI_KeepInMemory(true);
            }
            instance->Show();
            break;
        case APIPalMsg_ClosePalette:
            if (instance != nullptr) {
                instance->Hide();
            }
            break;
        case APIPalMsg_HidePalette_Begin:
            if (instance != nullptr && instance->IsVisible()) {
                instance->Hide();
            }
            break;
        case APIPalMsg_HidePalette_End:
            if (instance != nullptr && !instance->IsVisible()) {
                instance->Show();
            }
            break;
        case APIPalMsg_DisableItems_Begin:
            if (instance != nullptr && instance->IsVisible()) {
                instance->DisableItems();
            }
            break;
        case APIPalMsg_DisableItems_End:
            if (instance != nullptr && instance->IsVisible()) {
                instance->EnableItems();
            }
            break;
        case APIPalMsg_IsPaletteVisible:
            *(reinterpret_cast<bool*>(param)) = (instance != nullptr && instance->IsVisible());
            break;
        default:
            break;
    }
    return NoError;
}

GSErrCode ShilpSahiPalette::RegisterPaletteControlCallBack()
{
    return ACAPI_RegisterModelessWindow(
        GS::CalculateHashValue(PALETTE_GUID),
        PaletteControlCallBack,
        API_PalEnabled_FloorPlan + API_PalEnabled_Section + API_PalEnabled_Elevation +
        API_PalEnabled_InteriorElevation + API_PalEnabled_3D + API_PalEnabled_Detail +
        API_PalEnabled_Worksheet + API_PalEnabled_Layout + API_PalEnabled_DocumentFrom3D,
        GSGuid2APIGuid(PALETTE_GUID));
}

ShilpSahiPalette::ShilpSahiPalette()
    : DG::Palette(ACAPI_GetOwnResModule(), PALETTE_RES_ID, ACAPI_GetOwnResModule(), PALETTE_GUID),
      browser(GetReference(), 1)
{
    ACAPI_ProjectOperation_CatchProjectEvent(APINotify_Quit, NotificationHandler);
    Attach(*this);
    BeginEventProcessing();
    RegisterBridge();
    LoadFrontend();
}

ShilpSahiPalette::~ShilpSahiPalette()
{
    EndEventProcessing();
    Detach(*this);
}

void ShilpSahiPalette::PanelResized(const DG::PanelResizeEvent& ev)
{
    BeginMoveResizeItems();
    browser.Resize(ev.GetHorizontalChange(), ev.GetVerticalChange());
    EndMoveResizeItems();
}

void ShilpSahiPalette::PanelCloseRequested(const DG::PanelCloseRequestEvent&, bool* accepted)
{
    Hide();
    *accepted = true;
}

void ShilpSahiPalette::RegisterBridge()
{
    JS::Object* jsObj = new JS::Object("shilpSahi");
    jsObj->AddItem(new JS::Function("invoke", [](GS::Ref<JS::Base> param) -> GS::Ref<JS::Base> {
        GS::UniString inputStr;
        if (GS::Ref<JS::Value> val = GS::DynamicCast<JS::Value>(param)) {
            if (val->GetType() == JS::Value::STRING) {
                inputStr = val->GetString();
            }
        }
        std::string raw = inputStr.ToCStr().Get();

        std::string resultJson;
        if (raw.find("\"/api/checks/extract-bim\"") != std::string::npos) {
            const std::string rawBim = BimExtractor::ExtractCurrentModelJson();
            char* enriched = shilp_sahi_invoke("POST", "/api/checks/enrich-bim", rawBim.c_str());
            if (enriched != nullptr) {
                resultJson = enriched;
                shilp_sahi_free_string(enriched);
            } else {
                resultJson = "{\"status\":200,\"is_base64\":false,\"body\":" + rawBim + "}";
            }
        } else if (raw.find("\"/api/checks/archicad/highlight\"") != std::string::npos) {
            resultJson = ArchicadActions::HighlightFromRequestJson(raw);
        } else if (raw.find("\"/api/checks/archicad/deselect\"") != std::string::npos) {
            resultJson = ArchicadActions::ClearSelectionAndHighlightJson();
        } else if (raw.find("\"/api/checks/archicad/save-tags\"") != std::string::npos) {
            resultJson = ArchicadActions::SaveElementTagsJson(raw);
        } else {
            char* resp = shilp_sahi_invoke_envelope(raw.c_str());
            if (resp != nullptr) {
                resultJson = resp;
                shilp_sahi_free_string(resp);
            }
        }
        return new JS::Value(GS::UniString(resultJson.c_str()));
    }));
    browser.RegisterAsynchJSObject(jsObj);
}

void ShilpSahiPalette::LoadFrontend()
{
    const std::string url = ResolveFrontendUrl();
    browser.LoadURL(GS::UniString(url.c_str()));
}
