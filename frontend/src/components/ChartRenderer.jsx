import { useMemo, useState } from 'react'
import {
  ResponsiveContainer, BarChart, Bar, LineChart, Line, AreaChart, Area,
  PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ScatterChart, Scatter
} from 'recharts'
import { formatNumber } from '../utils/format'

const COLORS = ['#0f766e', '#2563eb', '#b45309', '#7c3aed', '#dc2626', '#0891b2', '#4f46e5', '#059669', '#ca8a04', '#be185d']

function valueTick(v) {
  if (typeof v === 'number' && Math.abs(v) >= 1000) return `${(v / 1000).toFixed(1)}k`
  return formatNumber(v)
}

export default function ChartRenderer({ chart, alternatives = [], height = 340 }) {
  const [type, setType] = useState(chart?.type || 'bar')
  const currentType = alternatives.includes(type) ? type : (chart?.type || 'bar')

  const data = chart?.data || []
  const xKey = chart?.x_key || 'name'
  const yKeys = chart?.y_keys?.length ? chart.y_keys : []
  const hasData = data.length > 0 && yKeys.length > 0

  const pieData = useMemo(() => {
    if (!hasData) return []
    const y = yKeys[0]
    return data.map((d) => ({ name: String(d[xKey] ?? ''), value: Number(d[y] ?? 0) }))
  }, [data, xKey, yKeys, hasData])

  if (!chart) return null

  if (chart.type === 'metric' || currentType === 'metric') {
    const row = data[0] || {}
    return (
      <div className="py-8 text-center">
        <div className="text-sm text-ink-muted mb-2">{chart.title}</div>
        <div className="text-4xl font-semibold tracking-tight text-ink">{formatNumber(row[yKeys[0]] ?? row.value)}</div>
      </div>
    )
  }

  if (!hasData) {
    return <div className="py-12 text-center text-sm text-ink-muted">No chart data available.</div>
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h4 className="text-sm font-semibold text-ink">{chart.title}</h4>
        {alternatives.length > 1 && (
          <div className="flex items-center gap-1 bg-surface rounded-lg p-1 border border-border">
            {alternatives.map((t) => (
              <button
                key={t}
                onClick={() => setType(t)}
                className={`px-2.5 py-1 text-xs rounded-md capitalize transition-colors ${currentType === t ? 'bg-surface-alt text-ink shadow-sm border border-border' : 'text-ink-muted hover:text-ink'}`}
              >
                {t.replace('_', ' ')}
              </button>
            ))}
          </div>
        )}
      </div>

      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          {currentType === 'line' ? (
            <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} />
              <YAxis tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} tickFormatter={valueTick} />
              <Tooltip contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Legend />
              {yKeys.map((k, i) => <Line key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]} strokeWidth={2.5} dot={false} />)}
            </LineChart>
          ) : currentType === 'area' ? (
            <AreaChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} />
              <YAxis tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} tickFormatter={valueTick} />
              <Tooltip contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Legend />
              {yKeys.map((k, i) => <Area key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]} fill={COLORS[i % COLORS.length]} fillOpacity={0.15} />)}
            </AreaChart>
          ) : currentType === 'pie' || currentType === 'donut' ? (
            <PieChart>
              <Tooltip contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Legend />
              <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={currentType === 'donut' ? 70 : 0} outerRadius={110} paddingAngle={2}>
                {pieData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
            </PieChart>
          ) : currentType === 'scatter' ? (
            <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid stroke="var(--border)" />
              <XAxis dataKey={xKey} name={xKey} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} />
              <YAxis dataKey={yKeys[0]} name={yKeys[0]} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} />
              <Tooltip cursor={{ strokeDasharray: '3 3' }} contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Scatter data={data} fill={COLORS[0]} />
            </ScatterChart>
          ) : currentType === 'horizontal_bar' ? (
            <BarChart data={data} layout="vertical" margin={{ top: 8, right: 16, left: 20, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis type="number" tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} tickFormatter={valueTick} />
              <YAxis type="category" dataKey={xKey} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} width={110} />
              <Tooltip contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Legend />
              {yKeys.map((k, i) => <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={[0, 4, 4, 0]} />)}
            </BarChart>
          ) : (
            <BarChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} />
              <YAxis tick={{ fontSize: 12, fill: 'var(--ink-muted)' }} tickFormatter={valueTick} />
              <Tooltip contentStyle={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--ink)' }} />
              <Legend />
              {yKeys.map((k, i) => <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />)}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  )
}
