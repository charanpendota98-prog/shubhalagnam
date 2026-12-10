import type { ReactNode, Ref } from "react";

type SurfaceProps = { themeClass: string; children: ReactNode };
const sheetClass = "w-[800px] min-w-[800px] mx-auto rounded-3xl border-4 p-8 shadow-2xl text-slate-900 space-y-6 relative overflow-hidden [overflow-wrap:anywhere]";

export function BiodataPreview({ te, themeClass, children }: SurfaceProps & { te: boolean }) {
  return (
    <div className="biodata-preview-region overflow-x-auto pb-4" role="region" aria-label={te ? "బయోడేటా పత్రం ప్రివ్యూ" : "Biodata document preview"} aria-describedby="biodata-preview-help" tabIndex={0}>
      <div id="biodata-canvas" data-biodata-canvas="true" data-biodata-preview="true" className={`${sheetClass} ${themeClass}`}>
        {children}
      </div>
    </div>
  );
}

export function BiodataExportSheet({ sheetRef, themeClass, children }: SurfaceProps & { sheetRef: Ref<HTMLDivElement> }) {
  return (
    <div className="fixed left-[-10000px] top-0 w-[800px] no-print" aria-hidden="true" inert>
      <div ref={sheetRef} id="biodata-export-sheet" data-biodata-canvas="true" className={`${sheetClass} ${themeClass}`}>
        {children}
      </div>
    </div>
  );
}
