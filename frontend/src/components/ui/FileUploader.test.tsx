import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FileUploader } from "@/components/ui/FileUploader";
import { ImagePreview } from "@/components/ui/ImagePreview";
import AnalyzePage from "@/app/(dashboard)/analyze/page";
import { assertNoAxeViolations } from "@/test/test-utils";

describe("FileUploader & ImagePreview", () => {
  it("supports valid file selection, drag-and-drop, keyboard browse, and axe accessibility", async () => {
    const user = userEvent.setup();
    const onFileSelect = vi.fn();
    const { container } = render(<FileUploader onFileSelect={onFileSelect} />);

    const fileInput = screen.getByLabelText("Upload retinal fundus image");
    const pngFile = new File(["png-bytes"], "fundus.png", { type: "image/png" });
    await user.upload(fileInput, pngFile);
    expect(onFileSelect).toHaveBeenCalledWith(pngFile);

    // Drag-and-drop interaction
    const jpgFile = new File(["jpg-bytes"], "scan.jpg", { type: "image/jpeg" });
    const dropzone = screen.getByTestId("file-dropzone");
    fireEvent.drop(dropzone, {
      dataTransfer: { files: [jpgFile] },
    });
    expect(onFileSelect).toHaveBeenCalledWith(jpgFile);

    // Keyboard-accessible Browse Files button
    const browseBtn = screen.getByRole("button", { name: "Browse Files" });
    browseBtn.focus();
    expect(browseBtn).toHaveFocus();

    await assertNoAxeViolations(container);
  });

  it("renders ImagePreview with accessible remove and replace actions", async () => {
    const user = userEvent.setup();
    const onReplace = vi.fn();
    const onRemove = vi.fn();
    const { container } = render(
      <ImagePreview
        src="/samples/sample-mild.svg"
        alt="Sample retinal scan"
        fileName="sample-mild.svg"
        fileMeta="12.4 KB"
        onReplace={onReplace}
        onRemove={onRemove}
      />
    );

    await user.click(screen.getByRole("button", { name: /Replace/i }));
    expect(onReplace).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Remove/i }));
    expect(onRemove).toHaveBeenCalledTimes(1);

    await assertNoAxeViolations(container);
  });

  it("rejects unsupported types and oversized files, and supports removing/replacing on /analyze", async () => {
    const user = userEvent.setup();
    render(<AnalyzePage />);

    // Unsupported file type
    const badTypeFile = new File(["pdf"], "report.pdf", { type: "application/pdf" });
    const input = screen.getByLabelText("Upload retinal fundus image");
    fireEvent.change(input, { target: { files: [badTypeFile] } });
    expect(
      screen.getByText(/Unsupported file format\. Please upload a PNG or JPG\/JPEG image\./i)
    ).toBeInTheDocument();

    // Oversized file (>20 MB)
    const bigFile = new File(["x"], "huge.png", { type: "image/png" });
    Object.defineProperty(bigFile, "size", { value: 21 * 1024 * 1024 });
    fireEvent.change(input, { target: { files: [bigFile] } });
    expect(
      screen.getByText(/File exceeds the 20 MB limit\./i)
    ).toBeInTheDocument();

    // Valid upload -> ImagePreview -> Remove -> Replace via sample
    const validFile = new File(["img"], "retina-ok.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [validFile] } });
    expect(screen.getByText("retina-ok.png")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Remove/i }));
    expect(screen.queryByText("retina-ok.png")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Upload retinal fundus image")).toBeInTheDocument();

    // Select sample image and replace it
    await user.click(screen.getByRole("button", { name: /Demo Sample B/i }));
    expect(screen.getByText("sample-moderate.svg")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Replace/i }));
    expect(screen.queryByText("sample-moderate.svg")).not.toBeInTheDocument();
  });
});

