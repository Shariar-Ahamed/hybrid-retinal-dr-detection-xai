import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import HomePage from "@/app/page";
import LoginPage from "@/app/(public)/login/page";
import RegisterPage from "@/app/(public)/register/page";
import DashboardPage from "@/app/(dashboard)/dashboard/page";
import AnalyzePage from "@/app/(dashboard)/analyze/page";
import AnalysisResultPage from "@/app/(dashboard)/analysis/[id]/page";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { assertNoAxeViolations } from "@/test/test-utils";

describe("Page-level axe accessibility & layout keyboard checks", () => {
  it("passes axe-core checks on Landing page and supports ArrowRight on ICDR tabs", async () => {
    const user = userEvent.setup();
    const { container } = render(<HomePage />);
    await assertNoAxeViolations(container);

    const grade2Tab = screen.getByRole("tab", { name: /Grade 2/i });
    grade2Tab.focus();
    await user.keyboard("{ArrowRight}");
    const grade3Tab = screen.getByRole("tab", { name: /Grade 3/i });
    expect(grade3Tab).toHaveAttribute("aria-selected", "true");
    expect(grade3Tab).toHaveFocus();
  });

  it("passes axe-core checks on Login and Register pages", async () => {
    const loginRender = render(<LoginPage />);
    await assertNoAxeViolations(loginRender.container);
    loginRender.unmount();

    const regRender = render(<RegisterPage />);
    await assertNoAxeViolations(regRender.container);
    regRender.unmount();
  });

  it("passes axe-core checks on DashboardShell + DashboardPage and supports mobile drawer focus lifecycle", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <DashboardShell>
        <DashboardPage />
      </DashboardShell>
    );
    await assertNoAxeViolations(container);

    const menuTrigger = screen.getByRole("button", {
      name: "Open sidebar navigation",
    });
    expect(menuTrigger).toHaveAttribute("aria-expanded", "false");
    menuTrigger.focus();
    await user.click(menuTrigger);
    expect(menuTrigger).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByRole("dialog", { name: "Mobile sidebar navigation" })
    ).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("dialog", { name: "Mobile sidebar navigation" })
    ).not.toBeInTheDocument();
    expect(menuTrigger).toHaveFocus();
  });

  it("passes axe-core checks on AnalyzePage and AnalysisResultPage", async () => {
    const analyzeRender = render(<AnalyzePage />);
    await assertNoAxeViolations(analyzeRender.container);
    analyzeRender.unmount();

    const resultRender = render(<AnalysisResultPage />);
    await assertNoAxeViolations(resultRender.container);
    resultRender.unmount();
  });
});
