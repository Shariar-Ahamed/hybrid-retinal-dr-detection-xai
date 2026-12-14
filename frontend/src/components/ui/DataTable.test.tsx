import React, { useMemo, useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { assertNoAxeViolations } from "@/test/test-utils";

interface RowItem {
  id: string;
  name: string;
  status: string;
}

function FilterableTableHarness({ rows }: { rows: RowItem[] }) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const filtered = useMemo(
    () =>
      rows.filter((r) => {
        const matchesStatus =
          statusFilter === "ALL" || r.status === statusFilter;
        const matchesSearch =
          !search.trim() ||
          r.name.toLowerCase().includes(search.toLowerCase()) ||
          r.id.toLowerCase().includes(search.toLowerCase());
        return matchesStatus && matchesSearch;
      }),
    [rows, search, statusFilter]
  );

  const columns: DataTableColumn<RowItem>[] = [
    { key: "id", header: "ID", render: (r) => r.id },
    { key: "name", header: "Name", render: (r) => r.name },
    { key: "status", header: "Status", render: (r) => r.status },
  ];

  return (
    <div>
      <label htmlFor="statusFilter">Filter by status</label>
      <select
        id="statusFilter"
        aria-label="Filter by review status"
        value={statusFilter}
        onChange={(e) => setStatusFilter(e.target.value)}
      >
        <option value="ALL">All</option>
        <option value="Confirmed">Confirmed</option>
        <option value="Pending">Pending</option>
      </select>
      <input
        aria-label="Search rows"
        placeholder="Search by patient name or ID..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <DataTable
        columns={columns}
        data={filtered}
        rowKey={(r) => r.id}
        emptyState={
          <EmptyState
            title="No matching rows"
            description="No rows match filters"
            action={
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setStatusFilter("ALL");
                }}
              >
                Reset Filters
              </button>
            }
          />
        }
      />
    </div>
  );
}

describe("DataTable component & filtering", () => {
  it("renders accessible table rows and triggers row action callbacks", async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();

    const columns: DataTableColumn<RowItem>[] = [
      { key: "id", header: "ID", render: (r) => r.id },
      { key: "name", header: "Name", render: (r) => r.name },
      {
        key: "action",
        header: "Action",
        render: (r) => (
          <button type="button" onClick={() => onInspect(r.id)}>
            Inspect {r.id}
          </button>
        ),
      },
    ];

    const rows: RowItem[] = [
      { id: "PT-1", name: "Patient One", status: "Pending" },
      { id: "PT-2", name: "Patient Two", status: "Confirmed" },
    ];

    const { container } = render(
      <DataTable columns={columns} data={rows} rowKey={(r) => r.id} />
    );

    const table = screen.getByRole("table");
    expect(table).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader")).toHaveLength(3);
    expect(screen.getByText("Patient One")).toBeInTheDocument();
    expect(screen.getByText("Patient Two")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Inspect PT-2" }));
    expect(onInspect).toHaveBeenCalledWith("PT-2");

    await assertNoAxeViolations(container);
  });

  it("renders emptyState when provided data is empty", () => {
    const columns: DataTableColumn<RowItem>[] = [
      { key: "id", header: "ID", render: (r) => r.id },
    ];
    render(
      <DataTable
        columns={columns}
        data={[]}
        rowKey={(r) => r.id}
        emptyState={<EmptyState title="No rows" description="Nothing to show" />}
      />
    );
    expect(screen.getByText("No rows")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("filters rows by search and dropdown filter and resets cleanly", async () => {
    const user = userEvent.setup();
    render(
      <FilterableTableHarness
        rows={[
          { id: "PT-10", name: "Case Alpha", status: "Pending" },
          { id: "PT-20", name: "Case Beta", status: "Confirmed" },
        ]}
      />
    );

    expect(screen.getByText("Case Alpha")).toBeInTheDocument();
    expect(screen.getByText("Case Beta")).toBeInTheDocument();

    const statusSelect = screen.getByLabelText("Filter by review status");
    await user.selectOptions(statusSelect, "Confirmed");
    expect(screen.queryByText("Case Alpha")).not.toBeInTheDocument();
    expect(screen.getByText("Case Beta")).toBeInTheDocument();

    const searchInput = screen.getByPlaceholderText(
      /Search by patient name or ID/i
    );
    await user.type(searchInput, "NoSuchRecord");
    expect(screen.getByText("No matching rows")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Reset Filters" }));
    expect(screen.getByText("Case Alpha")).toBeInTheDocument();
  });
});
