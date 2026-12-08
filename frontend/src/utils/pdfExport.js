import { jsPDF } from 'jspdf'
import { formatCurrency, formatDate } from './formatters'

/**
 * Export a structured, multi-section Project Brief PDF using jsPDF.
 */
export function exportProjectBriefPDF({ project, briefDoc, deliverables = [] }) {
  const doc = new jsPDF({ unit: 'pt', format: 'a4' })
  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  const margin = 44
  const contentWidth = pageWidth - margin * 2
  let y = 52

  const ensureSpace = (needed = 40) => {
    if (y + needed > pageHeight - 48) {
      doc.addPage()
      y = 48
    }
  }

  // Header Banner
  doc.setFillColor(11, 25, 46)
  doc.rect(0, 0, pageWidth, 88, 'F')
  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(18)
  doc.text('BriefReady — Official Project Brief', margin, 36)
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(10)
  doc.setTextColor(148, 163, 184)
  doc.text('From Project Clarity to Continuous Scope Management', margin, 54)
  doc.text(
    `${project?.current_version > 0 ? `Version ${project.current_version}` : 'Draft (Not Agreed)'}  |  Status: ${(project?.status || 'active').toUpperCase()}`,
    margin,
    70
  )

  y = 112

  // Project Overview Box
  doc.setTextColor(15, 23, 42)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(14)
  doc.text(project?.name || 'Project Brief', margin, y)
  y += 20

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(10)
  doc.setTextColor(51, 65, 85)
  const metaLines = [
    `Client: ${project?.client_name || 'N/A'} (${project?.client_email || 'N/A'})`,
    `Freelancer: ${project?.freelancer_name || 'N/A'}`,
    `Official Budget: ${formatCurrency(project?.budget, project?.currency)}  |  Deadline: ${formatDate(project?.deadline)} (${project?.duration_days || 0} days)`,
    `AI Analysis Engine: ${briefDoc?.ai_mode === 'live_llm' ? `Live LLM (${briefDoc?.ai_model})` : `BriefReady NLP Engine (${briefDoc?.ai_model || 'rule-based'})`}`,
  ]
  metaLines.forEach((line) => {
    doc.text(line, margin, y)
    y += 15
  })
  y += 8

  const addSection = (title, items, emptyMsg = 'None specified.') => {
    ensureSpace(50)
    doc.setFillColor(239, 246, 255)
    doc.rect(margin, y, contentWidth, 22, 'F')
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(11)
    doc.setTextColor(29, 78, 216)
    doc.text(title, margin + 8, y + 15)
    y += 32

    doc.setFont('helvetica', 'normal')
    doc.setFontSize(9.5)
    doc.setTextColor(30, 41, 59)

    if (!items || items.length === 0) {
      doc.text(emptyMsg, margin + 6, y)
      y += 18
      return
    }

    items.forEach((item) => {
      const wrapped = doc.splitTextToSize(`• ${item}`, contentWidth - 12)
      ensureSpace(wrapped.length * 13 + 8)
      doc.text(wrapped, margin + 6, y)
      y += wrapped.length * 13 + 5
    })
    y += 8
  }

  const brief = briefDoc?.current_brief || {}
  const meta = brief.extracted_metadata || {}

  addSection('Extracted Request Metadata', [
    `Target Platform: ${meta.target_platform || 'Not specified'}`,
    `Mentioned Budget in Request: ${meta.mentioned_budget || 'Not specified'}`,
    `Mentioned Timeline in Request: ${meta.mentioned_timeline || 'Not specified'}`,
    `Goal Summary: ${meta.client_goal_summary || 'Not specified'}`,
  ])

  if (brief.project_overview) {
    addSection('Project Overview', [brief.project_overview])
  }
  if (brief.project_objectives?.length) {
    addSection('Project Objectives', brief.project_objectives)
  }
  if (brief.technical_scope?.length) {
    addSection('Technical Scope', brief.technical_scope)
  }
  if (brief.dependencies?.length) {
    addSection('Dependencies', brief.dependencies)
  }

  addSection('1. Confirmed Requirements', brief.confirmed_requirements)
  addSection('2. Unclear Requirements (Needs Clarification)', brief.unclear_requirements)
  addSection('3. Missing Information', brief.missing_information)
  addSection('4. Original Client Quotes (Verbatim)', brief.original_client_quotes)

  const delivLines = deliverables.length
    ? deliverables.map(
        (d) => `[${d.is_completed ? 'DONE' : 'TODO'}] ${d.title}${d.description ? ` — ${d.description}` : ''} (${d.category})`
      )
    : (brief.deliverables_checklist || []).map((d) => `[TODO] ${d.title}${d.description ? ` — ${d.description}` : ''}`)

  addSection('5. Deliverables Checklist', delivLines)
  addSection('6. Questions for Client', brief.questions_for_client)
  addSection('7. Suggested Assumptions (Unconfirmed)', brief.suggested_assumptions)

  if (briefDoc?.raw_client_request) {
    addSection('Original Raw Client Request', [briefDoc.raw_client_request])
  }

  const safeName = (project?.name || 'BriefReady_Project').replace(/[^a-z0-9-_]+/gi, '_')
  doc.save(`${safeName}_Brief.pdf`)
}
