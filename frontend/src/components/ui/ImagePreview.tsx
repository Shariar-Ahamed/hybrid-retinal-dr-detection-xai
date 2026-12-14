import React from "react";
import { RefreshCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/Button";

export interface ImagePreviewProps {
  src: string;
  alt: string;
  fileName: string;
  fileMeta?: string;
  onReplace?: () => void;
  onRemove?: () => void;
}

export function ImagePreview({
  src,
  alt,
  fileName,
  fileMeta,
  onReplace,
  onRemove,
}: ImagePreviewProps) {
  return (
    <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
      <div className="relative overflow-hidden rounded-xl bg-[#0B1120] aspect-[16/10] flex items-center justify-center">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={src}
          alt={alt}
          className="h-full w-full object-contain"
        />
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-semibold text-[#0F172A] truncate">
            {fileName}
          </p>
          {fileMeta && (
            <p className="text-xs text-[#64748B]">{fileMeta}</p>
          )}
        </div>

        {(onReplace || onRemove) && (
          <div className="flex items-center gap-2 shrink-0">
            {onReplace && (
              <Button type="button" variant="outline" size="sm" onClick={onReplace}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Replace
              </Button>
            )}
            {onRemove && (
              <Button type="button" variant="ghost" size="sm" onClick={onRemove}>
                <Trash2 className="h-3.5 w-3.5 text-[#EF4444]" aria-hidden="true" />
                Remove
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
