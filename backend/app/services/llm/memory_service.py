from typing import Any, Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..auth_service import new_id, utc_now_iso


class ProjectMemoryService:
    """
    Project-specific conversation memory and LLM analysis audit store.
    Strictly isolated per project_id; never mixes data between clients or projects.
    """

    @staticmethod
    async def append_memory(
        db: AsyncIOMotorDatabase,
        *,
        project_id: str,
        entry_type: str,
        actor_role: str,
        actor_name: str,
        content: str,
        structured_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        doc = {
            "id": new_id(),
            "project_id": project_id,
            "entry_type": entry_type,
            "actor_role": actor_role,
            "actor_name": actor_name,
            "content": content,
            "structured_data": structured_data or {},
            "created_at": utc_now_iso(),
        }
        await db.project_conversation_history.insert_one(dict(doc))
        return doc

    @staticmethod
    async def record_analysis_history(
        db: AsyncIOMotorDatabase,
        *,
        project_id: str,
        analysis_type: str,
        ai_mode: str,
        ai_model: str,
        prompt_version: str,
        validation_status: str,
        input_summary: str,
        output_summary: Dict[str, Any],
        triggered_by_id: str,
        triggered_by_role: str,
    ) -> Dict[str, Any]:
        doc = {
            "id": new_id(),
            "project_id": project_id,
            "analysis_type": analysis_type,
            "ai_mode": ai_mode,
            "ai_model": ai_model,
            "prompt_version": prompt_version,
            "validation_status": validation_status,
            "input_summary": input_summary[:500],
            "output_summary": output_summary,
            "triggered_by_id": triggered_by_id,
            "triggered_by_role": triggered_by_role,
            "created_at": utc_now_iso(),
        }
        await db.llm_analysis_history.insert_one(dict(doc))
        return doc

    @staticmethod
    async def get_memory_timeline(db: AsyncIOMotorDatabase, project_id: str, limit: int = 200) -> List[Dict[str, Any]]:
        return (
            await db.project_conversation_history.find({"project_id": project_id}, {"_id": 0})
            .sort("created_at", 1)
            .to_list(length=limit)
        )

    @staticmethod
    async def get_analysis_history(db: AsyncIOMotorDatabase, project_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        return (
            await db.llm_analysis_history.find({"project_id": project_id}, {"_id": 0})
            .sort("created_at", -1)
            .to_list(length=limit)
        )

    @staticmethod
    async def build_isolated_project_memory(db: AsyncIOMotorDatabase, project_id: str) -> Dict[str, Any]:
        """
        Aggregate all prior clarification questions, client answers, brief state, and approved scope changes
        exclusively for `project_id`.
        """
        clarifications = (
            await db.clarifications.find({"project_id": project_id}, {"_id": 0})
            .sort("created_at", 1)
            .to_list(length=300)
        )
        answers_docs = (
            await db.clarification_answers.find({"project_id": project_id}, {"_id": 0})
            .sort("created_at", 1)
            .to_list(length=300)
        )
        brief_doc = await db.project_briefs.find_one({"project_id": project_id}, {"_id": 0})
        scope_versions = (
            await db.scope_versions.find({"project_id": project_id}, {"_id": 0})
            .sort("version_number", 1)
            .to_list(length=100)
        )
        timeline = await ProjectMemoryService.get_memory_timeline(db, project_id)

        previous_questions: List[str] = []
        answered_clarifications: List[Dict[str, str]] = []

        for c in clarifications:
            q_text = (c.get("question") or "").strip()
            if q_text:
                previous_questions.append(q_text)
            ans_text = (c.get("answer") or "").strip()
            if ans_text:
                answered_clarifications.append(
                    {
                        "clarification_id": c["id"],
                        "question": q_text,
                        "context": c.get("context", ""),
                        "answer": ans_text,
                        "answered_by": c.get("answered_by_name", "Client"),
                    }
                )

        # Include any standalone answer records not yet mapped
        seen_cid = {a["clarification_id"] for a in answered_clarifications}
        for a in answers_docs:
            cid = a.get("clarification_id")
            if cid and cid not in seen_cid and a.get("answer"):
                answered_clarifications.append(
                    {
                        "clarification_id": cid,
                        "question": a.get("question", ""),
                        "context": "",
                        "answer": a["answer"],
                        "answered_by": a.get("answered_by_name", "Client"),
                    }
                )

        approved_features = []
        if brief_doc:
            approved_features = list((brief_doc.get("current_brief") or {}).get("approved_features") or [])

        return {
            "project_id": project_id,
            "previous_questions": previous_questions,
            "answered_clarifications": answered_clarifications,
            "combined_answers_text": " ".join(
                f"{item['question']} {item['answer']}" for item in answered_clarifications
            ),
            "approved_features": approved_features,
            "scope_versions_count": len(scope_versions),
            "timeline_count": len(timeline),
        }


memory_service = ProjectMemoryService()
