import axe from "axe-core";
import { expect } from "vitest";

let axeQueue: Promise<void> = Promise.resolve();

/**
 * Runs axe-core accessibility rules against a rendered container inside jsdom.
 * Color-contrast is disabled in jsdom because computed CSS from Tailwind sheets
 * is not evaluated in jsdom; color contrast is checked via live Chrome CDP axe-core.
 */
export async function assertNoAxeViolations(container: HTMLElement): Promise<void> {
  let violations: string[] = [];
  axeQueue = axeQueue.then(async () => {
    const results = await axe.run(container, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    violations = results.violations.map(
      (v) =>
        `${v.id} (${v.impact}): ${v.description} -> ${v.nodes
          .map((n) => n.target.join(" "))
          .join(", ")}`
    );
  });
  await axeQueue;
  expect(violations).toEqual([]);
}
