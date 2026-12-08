#ifndef SHILP_SAHI_CORE_H
#define SHILP_SAHI_CORE_H

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Initialize the Rust core with writable data directory (for nbc_checker.db & exports),
 * bundled resource directory (for NBC PDF & pdfium library), and Archicad version string.
 * Returns 0 on success, non-zero on error.
 */
int shilp_sahi_init(const char* data_dir_utf8, const char* resource_dir_utf8, const char* archicad_version_utf8);

/**
 * Dispatch an API-compatible request (e.g. GET /api/health, POST /api/checks/run)
 * and return a newly allocated UTF-8 JSON response string:
 *   { "status": 200, "headers": {...}, "body": <json or base64>, "is_base64": false }
 * Caller MUST free the returned pointer with shilp_sahi_free_string().
 */
char* shilp_sahi_invoke(const char* method_utf8, const char* path_utf8, const char* body_json_utf8);

/**
 * Dispatch a JSON envelope { "method": "...", "path": "...", "body": "..." }.
 * Caller MUST free the returned pointer with shilp_sahi_free_string().
 */
char* shilp_sahi_invoke_envelope(const char* envelope_json_utf8);

/**
 * Return the ephemeral localhost port serving embedded frontend/ assets in-memory (0 on error).
 */
unsigned short shilp_sahi_asset_port(void);

/**
 * Callback registered by the native C++ host to render a PDF page (1-based) to a PNG file.
 * Returns 0 on success, non-zero on error.
 */
typedef int (*ShilpSahiPdfRenderFn)(const char* pdf_path_utf8, int page_one_based, int dpi, const char* out_png_utf8);

/**
 * Register the host's native PDF page renderer callback.
 */
void shilp_sahi_set_pdf_renderer(ShilpSahiPdfRenderFn fn);

/**
 * Free a string returned by shilp_sahi_invoke().
 */
void shilp_sahi_free_string(char* ptr);

#ifdef __cplusplus
}
#endif

#endif /* SHILP_SAHI_CORE_H */
