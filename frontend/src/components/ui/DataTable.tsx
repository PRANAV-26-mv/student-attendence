"use client";

import { useId } from "react";

export interface ColumnDef<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
}

export function DataTable<T>({
  caption,
  columns,
  rows,
  emptyText = "No records available.",
  rowKey,
}: {
  caption: string;
  columns: ColumnDef<T>[];
  rows: T[];
  emptyText?: string;
  rowKey: (row: T, idx: number) => string | number;
}) {
  const captionId = useId();

  if (rows.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-[var(--border-glass)] bg-[var(--bg-glass)] p-8 text-center text-sm text-[var(--text-muted)]">
        {emptyText}
      </div>
    );
  }

  return (
    <div
      tabIndex={0}
      role="region"
      aria-labelledby={captionId}
      className="scip-table-wrapper glass-card"
    >
      <table className="scip-table">
        <caption id={captionId} className="visually-hidden">
          {caption}
        </caption>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className="font-semibold text-[var(--text-main)]">
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr
              key={rowKey(row, idx)}
              className="transition-colors hover:bg-[var(--bg-lavender)]/40"
            >
              {columns.map((col) => (
                <td key={col.key} data-label={col.header}>
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
