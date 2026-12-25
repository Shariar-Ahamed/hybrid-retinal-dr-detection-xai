"use client";

import React, { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/Button";

export interface FileUploaderProps {
  onFileSelect: (file: File) => void;
  accept?: string;
  maxSizeMb?: number;
  error?: string | null;
}

export function FileUploader({
  onFileSelect,
  accept = "image/png,image/jpeg,image/jpg",
  maxSizeMb = 20,
  error,
}: FileUploaderProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    onFileSelect(files[0]);
  };

  return (
    <div>
      <div
        data-testid="file-dropzone"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`rounded-2xl border-2 border-dashed p-6 sm:p-8 text-center transition-colors cursor-pointer ${
          dragging
            ? "border-[#2563EB] bg-[#EFF6FF]"
            : error
              ? "border-[#FCA5A5] bg-[#FEF2F2]/40"
              : "border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#2563EB] hover:bg-[#EFF6FF]/40"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          aria-label="Upload retinal fundus image"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white border border-[#E2E8F0] text-[#2563EB] shadow-xs mb-3">
          <UploadCloud className="h-6 w-6" aria-hidden="true" />
        </div>
        <p className="text-sm font-bold text-[#0F172A]">
          Drag and drop a retinal fundus image here
        </p>
        <p className="mt-1 text-xs text-[#64748B]">
          Supported formats: PNG, JPG, JPEG • Max file size {maxSizeMb} MB
        </p>
        <div className="mt-4">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
          >
            Browse Files
          </Button>
        </div>
      </div>

      {error && (
        <p role="alert" className="mt-2 text-xs font-semibold text-[#B91C1C]">
          {error}
        </p>
      )}
    </div>
  );
}
