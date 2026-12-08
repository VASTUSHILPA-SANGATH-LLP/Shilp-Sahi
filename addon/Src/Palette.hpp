#ifndef SHILP_SAHI_PALETTE_HPP
#define SHILP_SAHI_PALETTE_HPP

#include "ACAPinc.h"
#include "DGModule.hpp"
#include "DGBrowser.hpp"

class ShilpSahiPalette : public DG::Palette, public DG::PanelObserver {
public:
    ~ShilpSahiPalette() override;
    static void Toggle();
    static void DestroyInstance();
    static GSErrCode RegisterPaletteControlCallBack();

private:
    ShilpSahiPalette();

    void PanelResized(const DG::PanelResizeEvent& ev) override;
    void PanelCloseRequested(const DG::PanelCloseRequestEvent& ev, bool* accepted) override;

    void RegisterBridge();
    void LoadFrontend();

    static GSErrCode PaletteControlCallBack(Int32 referenceID, API_PaletteMessageID messageID, GS::IntPtr param);

    DG::Browser browser;
    static GS::Ref<ShilpSahiPalette> instance;
};

#endif
