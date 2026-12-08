#include "ACAPinc.h"
#include "Palette.hpp"
#include "PdfRenderer.hpp"
#include "shilp_sahi_core.h"

#include <cstdlib>
#include <filesystem>
#include <string>

namespace {

constexpr short MENU_RES_ID = 32500;

std::string ResolveWritableDataDir()
{
#ifdef _WIN32
    const char* localAppData = std::getenv("LOCALAPPDATA");
    std::filesystem::path base = localAppData ? localAppData : ".";
    return (base / "ShilpSahi").string();
#else
    const char* home = std::getenv("HOME");
    std::filesystem::path base = home ? home : ".";
    return (base / "Library" / "Application Support" / "ShilpSahi").string();
#endif
}

GSErrCode MenuCommandHandler(const API_MenuParams* menuParams)
{
    if (menuParams->menuItemRef.menuResID == MENU_RES_ID && menuParams->menuItemRef.itemIndex == 1) {
        ShilpSahiPalette::Toggle();
    }
    return NoError;
}

} // namespace

API_AddonType CheckEnvironment(API_EnvirParams* envir)
{
    RSGetIndString(&envir->addOnInfo.name, 32000, 1, ACAPI_GetOwnResModule());
    RSGetIndString(&envir->addOnInfo.description, 32000, 2, ACAPI_GetOwnResModule());
    return APIAddon_Preload;
}

GSErrCode RegisterInterface(void)
{
    return ACAPI_MenuItem_RegisterMenu(MENU_RES_ID, 0, MenuCode_UserDef, MenuFlag_Default);
}

GSErrCode Initialize(void)
{
    const std::string dataDir = ResolveWritableDataDir();
    const std::string acVer = "AC" + std::to_string(AC_VERSION);
    shilp_sahi_set_pdf_renderer(PdfRenderer::RenderPageToPng);
    shilp_sahi_init(dataDir.c_str(), dataDir.c_str(), acVer.c_str());

    GSErrCode err = ACAPI_MenuItem_InstallMenuHandler(MENU_RES_ID, MenuCommandHandler);
    if (err != NoError) {
        return err;
    }
    return ShilpSahiPalette::RegisterPaletteControlCallBack();
}

GSErrCode FreeData(void)
{
    return NoError;
}
