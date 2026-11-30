import { formatNumber } from '../utils/format'

export default function DataTable({ columns = [], rows = [], maxHeight = '420px' }) {
  if (!columns.length) {
    return <div className="py-8 text-center text-sm text-ink-muted">No table data available.</div>
  }

  return (
    <div className="overflow-auto border border-border rounded-lg" style={{ maxHeight }}>
      <table className="w-full text-sm min-w-[480px]">
        <thead className="bg-surface sticky top-0 z-10">
          <tr>
            {columns.map((col) => (
              <th key={col} className="text-left px-3 py-2.5 font-medium text-ink-muted border-b border-border whitespace-nowrap">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={columns.length} className="px-3 py-8 text-center text-ink-muted">No rows</td></tr>
          ) : rows.map((row, i) => (
            <tr key={i} className="border-b border-border last:border-b-0 hover:bg-surface/50">
              {columns.map((col) => {
                const val = row[col]
                const isNull = val === null || val === undefined || val === ''
                return (
                  <td key={col} className={`px-3 py-2.5 whitespace-nowrap ${isNull ? 'text-ink-faint italic' : 'text-ink'}`}>
                    {isNull ? 'NULL' : formatNumber(val)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
