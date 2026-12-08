#include "PdfRenderer.hpp"

#ifdef _WIN32

#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Storage.h>
#include <winrt/Windows.Storage.Streams.h>
#include <winrt/Windows.Data.Pdf.h>

#include <algorithm>
#include <mutex>
#include <string>

namespace {

std::wstring Utf8ToWide(const char* s)
{
    if (!s || !*s) return {};
    int len = MultiByteToWideChar(CP_UTF8, 0, s, -1, nullptr, 0);
    if (len <= 1) return {};
    std::wstring out(static_cast<size_t>(len - 1), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s, -1, out.data(), len);
    return out;
}

std::mutex g_pdfMutex;
std::wstring g_cachedPdfPath;
winrt::Windows::Data::Pdf::PdfDocument g_cachedDoc{ nullptr };

} // namespace

int PdfRenderer::RenderPageToPng(const char* pdf_path_utf8, int page_one_based, int dpi, const char* out_png_utf8)
{
    if (!pdf_path_utf8 || !out_png_utf8 || page_one_based < 1) {
        return 1;
    }
    const std::wstring pdfW = Utf8ToWide(pdf_path_utf8);
    const std::wstring outW = Utf8ToWide(out_png_utf8);
    if (pdfW.empty() || outW.empty()) {
        return 2;
    }

    try {
        std::lock_guard<std::mutex> lock(g_pdfMutex);
        winrt::init_apartment(winrt::apartment_type::multi_threaded);

        if (g_cachedDoc == nullptr || g_cachedPdfPath != pdfW) {
            auto file = winrt::Windows::Storage::StorageFile::GetFileFromPathAsync(pdfW).get();
            g_cachedDoc = winrt::Windows::Data::Pdf::PdfDocument::LoadFromFileAsync(file).get();
            g_cachedPdfPath = pdfW;
        }
        if (g_cachedDoc == nullptr) {
            return 3;
        }

        const uint32_t pageIdx = static_cast<uint32_t>(page_one_based - 1);
        if (pageIdx >= g_cachedDoc.PageCount()) {
            return 4;
        }

        auto page = g_cachedDoc.GetPage(pageIdx);
        const auto sz = page.Size();
        const double safeDpi = std::clamp(static_cast<double>(dpi), 72.0, 250.0);
        const uint32_t targetW = std::max(400u, static_cast<uint32_t>((sz.Width / 96.0) * safeDpi));

        winrt::Windows::Data::Pdf::PdfPageRenderOptions opts;
        opts.DestinationWidth(targetW);

        // Create destination PNG file
        std::wstring outDir = outW;
        std::wstring outName = outW;
        size_t slash = outW.find_last_of(L"\\/");
        if (slash != std::wstring::npos) {
            outDir = outW.substr(0, slash);
            outName = outW.substr(slash + 1);
        }
        auto folder = winrt::Windows::Storage::StorageFolder::GetFolderFromPathAsync(outDir).get();
        auto outFile = folder.CreateFileAsync(outName, winrt::Windows::Storage::CreationCollisionOption::ReplaceExisting).get();
        auto stream = outFile.OpenAsync(winrt::Windows::Storage::FileAccessMode::ReadWrite).get();
        page.RenderToStreamAsync(stream, opts).get();
        stream.FlushAsync().get();
        stream.Close();
        return 0;
    } catch (...) {
        g_cachedDoc = nullptr;
        g_cachedPdfPath.clear();
        return 5;
    }
}

#else

int PdfRenderer::RenderPageToPng(const char*, int, int, const char*)
{
    return 1;
}

#endif
