import React from 'react'
import { Cpu, Sparkles } from 'lucide-react'

export default function AIBadge({ aiMode, aiModel, notice }) {
  const isLive = aiMode === 'live_llm'
  return (
    <div
      className={`flex flex-wrap items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs ${
        isLive
          ? 'border-electric-200 bg-electric-50/70 text-electric-800'
          : 'border-cyanbrand-100 bg-cyanbrand-50/80 text-slate-700'
      }`}
    >
      {isLive ? (
        <Sparkles className="h-4 w-4 text-electric-600 shrink-0" />
      ) : (
        <Cpu className="h-4 w-4 text-cyanbrand-600 shrink-0" />
      )}
      <span className="font-semibold">
        {isLive ? `Live LLM (${aiModel})` : `BriefReady NLP Engine (${aiModel || 'rule-based'})`}
      </span>
      {notice && <span className="text-slate-600">— {notice}</span>}
    </div>
  )
}
