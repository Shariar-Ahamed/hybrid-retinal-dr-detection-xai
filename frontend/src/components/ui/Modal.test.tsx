import React, { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Modal } from "@/components/ui/Modal";
import { assertNoAxeViolations } from "@/test/test-utils";

function ModalHarness() {
  const [open, setOpen] = useState(false);

  return (
    <div>
      <button type="button" onClick={() => setOpen(true)}>
        Open Dialog
      </button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Clinical Triage Preview"
        subtitle="Verify accessibility semantics"
      >
        <p>Modal body content</p>
        <button type="button" onClick={() => setOpen(false)}>
          Confirm Action
        </button>
      </Modal>
    </div>
  );
}

describe("Modal component", () => {
  it("opens, traps focus, closes with Escape or close button, and restores trigger focus", async () => {
    const user = userEvent.setup();
    const { container } = render(<ModalHarness />);

    const trigger = screen.getByRole("button", { name: "Open Dialog" });
    trigger.focus();
    await user.click(trigger);

    const dialog = screen.getByRole("dialog", { name: "Clinical Triage Preview" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toBeInTheDocument();

    const closeBtn = screen.getByRole("button", { name: "Close modal" });
    const confirmBtn = screen.getByRole("button", { name: "Confirm Action" });

    // Initial focus moved inside the modal
    expect(closeBtn).toHaveFocus();

    // Tab moves to Confirm Action, then wraps back to Close modal (focus trap)
    await user.tab();
    expect(confirmBtn).toHaveFocus();
    await user.tab();
    expect(closeBtn).toHaveFocus();

    // Shift+Tab wraps backward to last focusable element
    await user.tab({ shift: true });
    expect(confirmBtn).toHaveFocus();

    // Escape closes and restores focus to trigger
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();

    // Reopen and close via close button
    await user.click(trigger);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close modal" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();

    await assertNoAxeViolations(container);
  });

  it("passes axe-core checks while open", async () => {
    const user = userEvent.setup();
    const { container } = render(<ModalHarness />);
    await user.click(screen.getByRole("button", { name: "Open Dialog" }));
    await assertNoAxeViolations(container);
  });
});

