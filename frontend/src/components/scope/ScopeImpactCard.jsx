import React from 'react'
import { AlertTriangle, ArrowRight, Calendar, CheckCircle2, Clock, Coins, Layers, Sparkles } from 'lucide-react'
import { formatCurrency, formatDate } from '../../utils/formatters'
import StatusBadge from '../common/StatusBadge'

export default function ScopeImpactCard({ impact, compact = false }) {
  if (!impact) return null
  const { currency } = impact
  const wb = impact.work_breakdown
  const hasHours = Number(impact.estimated_development_hours || 0) > 0
  const wbTasks = wb
    ? [
        { label: 'Frontend', hrs: Number(wb.frontend_hours || 0) },
        { label: 'Backend', hrs: Number(wb.backend_hours || 0) },
        { label: 'Database', hrs: Number(wb.database_hours || 0) },
        { label: 'API Integration', hrs: Number(wb.integration_hours || 0) },
        { label: 'Testing', hrs: Number(wb.testing_hours || 0) },
      ].filter((t) => t.hrs > 0)
    : []

  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold uppercase tracking-wider text-navy-800">
            Scope Impact Analyzer
          </span>
          <StatusBadge status={impact.overall_impact_level} />
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
            impact.is_estimate
              ? 'bg-amber-100 text-amber-800'
              : 'bg-emerald-100 text-emerald-800'
          }`}
        >
          {impact.is_estimate ? (
            <AlertTriangle className="h-3 w-3" />
          ) : (
            <CheckCircle2 className="h-3 w-3" />
          )}
          {impact.is_estimate ? 'ESTIMATE ONLY' : 'APPLIED TO SCOPE'}
        </span>
      </div>

      <div className={`grid gap-3 ${compact ? 'grid-cols-1 sm:grid-cols-3' : 'grid-cols-1 md:grid-cols-4'}`}>
        {/* Original & Updated Budget */}
        <div className="rounded-xl bg-white border border-slate-200/80 p-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Coins className="h-3.5 w-3.5 text-electric-600" />
            <span>{impact.is_estimate ? 'Budget Impact' : 'Updated Project Budget'}</span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1.5 text-sm flex-wrap">
            <span className="text-slate-500">{formatCurrency(impact.current_budget, currency)}</span>
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <span className="font-bold text-slate-900">
              {formatCurrency(impact.estimated_updated_budget, currency)}
            </span>
          </div>
          <p className="mt-1 text-xs font-semibold text-electric-600">
            +{formatCurrency(impact.additional_cost, currency)} ({impact.budget_increase_percent}%)
          </p>
          {Number(impact.original_project_budget || 0) > 0 &&
            Number(impact.original_project_budget) !== Number(impact.current_budget) && (
              <p className="mt-0.5 text-[10px] text-slate-400">
                Original baseline: {formatCurrency(impact.original_project_budget, currency)}
              </p>
            )}
        </div>

        {/* Development Hours & Hourly Rate */}
        <div className="rounded-xl bg-white border border-slate-200/80 p-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Clock className="h-3.5 w-3.5 text-amber-600" />
            <span>Development Effort</span>
          </div>
          <p className="mt-1.5 text-lg font-bold text-slate-900">
            {hasHours ? `${impact.estimated_development_hours} hrs` : `+${impact.additional_days}d`}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {hasHours && impact.hourly_rate
              ? `${impact.estimated_development_hours} hrs × ${formatCurrency(impact.hourly_rate, currency)}/hr`
              : hasHours
              ? 'Hourly rate not configured'
              : 'Manual day estimate'}
          </p>
        </div>

        {/* Working Days & Deadline Impact */}
        <div className="rounded-xl bg-white border border-slate-200/80 p-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Calendar className="h-3.5 w-3.5 text-cyanbrand-600" />
            <span>{impact.is_estimate ? 'Additional Working Days' : 'Timeline Updated'}</span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1.5 text-sm">
            <span className="font-bold text-slate-900">
              +{impact.additional_working_days || impact.additional_days} day(s)
            </span>
            {hasHours && (
              <span className="text-[11px] text-slate-500">
                ({impact.estimated_development_hours}h ÷ {impact.daily_working_hours || 6}h/day)
              </span>
            )}
          </div>
          <p className="mt-1 text-xs font-semibold text-cyanbrand-600">
            Deadline → {formatDate(impact.estimated_updated_deadline)} ({impact.estimated_updated_duration_days}d total)
          </p>
        </div>

        {/* Deliverables Impact */}
        <div className="rounded-xl bg-white border border-slate-200/80 p-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Layers className="h-3.5 w-3.5 text-navy-700" />
            <span>Additional Deliverables</span>
          </div>
          <p className="mt-1.5 text-lg font-bold text-slate-900">
            +{impact.additional_deliverables_count}
          </p>
          <p className="mt-0.5 text-xs text-slate-500 truncate">
            {impact.additional_deliverables?.map((d) => d.title).join(', ') || 'None added'}
          </p>
        </div>
      </div>

      {/* Task-by-Task Work Breakdown */}
      {wbTasks.length > 0 && (
        <div className="rounded-xl bg-white border border-slate-200/80 p-3">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500 mb-2">
            Work Breakdown ({impact.estimated_development_hours} total hours)
          </div>
          <div className="flex flex-wrap gap-2">
            {wbTasks.map((t) => (
              <span
                key={t.label}
                className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700"
              >
                {t.label}: <strong>{t.hrs}h</strong>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* AI Estimation Explanation */}
      {impact.ai_estimation_explanation && (
        <div className="flex items-start gap-2 rounded-xl bg-white border border-slate-200/80 px-3 py-2.5 text-xs text-slate-600">
          <Sparkles className="h-3.5 w-3.5 text-electric-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold text-slate-800">AI Estimation Explanation: </span>
            {impact.ai_estimation_explanation}
          </div>
        </div>
      )}

      <p className="text-[11px] text-slate-500">{impact.estimate_label}</p>
    </div>
  )
}
