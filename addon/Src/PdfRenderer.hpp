#ifndef SHILP_SAHI_PDF_RENDERER_HPP
#define SHILP_SAHI_PDF_RENDERER_HPP

namespace PdfRenderer {
    /**
     * Native C callback matching ShilpSahiPdfRenderFn:
     * Renders 1-based PDF page to PNG at requested DPI.
     * Returns 0 on success, non-zero on error.
     */
    int RenderPageToPng(const char* pdf_path_utf8, int page_one_based, int dpi, const char* out_png_utf8);
}

#endif
