from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user, require_role
from ..models.budget_estimation import BudgetEstimationOut, BudgetEstimationRequest
from ..services.audit_service import record_activity
from ..services.llm import budget_estimator, memory_service

router = APIRouter(prefix="/api/projects/{project_id}/budget-estimate", tags=["AI Budget & Timeline Estimation"])


@router.get("", response_model=BudgetEstimationOut)
async def get_latest_budget_estimate(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Fetch the most recent AI budget & timeline estimate for a project."""
    await get_authorized_project(project_id, current_user, db)
    doc = await db.budget_estimations.find_one(
        {"project_id": project_id},
        {"_id": 0},
        sort=[("created_at", -1)],
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No budget estimate has been generated yet for this project.",
        )
    return doc


@router.get("/history", response_model=List[BudgetEstimationOut])
async def list_budget_estimate_history(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Return historical budget estimations for this project sorted newest-first."""
    await get_authorized_project(project_id, current_user, db)
    docs = (
        await db.budget_estimations.find({"project_id": project_id}, {"_id": 0})
        .sort("created_at", -1)
        .to_list(length=50)
    )
    return docs


@router.post("", response_model=BudgetEstimationOut)
async def generate_or_recalculate_budget_estimate(
    project_id: str,
    payload: BudgetEstimationRequest = BudgetEstimationRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Calculate or recalculate an independent, explainable AI budget & timeline estimate
    from confirmed project requirements, deliverables, approved proposals, clarifications,
    and configurable estimation assumptions.
    """
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    result = await budget_estimator.estimate(db, project=project, config=payload, user=current_user)

    await memory_service.append_memory(
        db,
        project_id=project_id,
        entry_type="budget_estimation",
        actor_role="freelancer",
        actor_name=current_user["name"],
        content=(
            f"Generated independent AI budget estimate: {result.cost_breakdown.recommended_budget:,.0f} {result.currency} "
            f"({result.parameter_analysis.estimated_development_hours} hrs, {result.timeline_estimate.estimated_working_days} working days)."
        ),
        structured_data={
            "estimation_id": result.id,
            "recommended_budget": result.cost_breakdown.recommended_budget,
            "total_hours": result.parameter_analysis.estimated_development_hours,
            "client_budget_status": result.client_budget_comparison.status,
        },
    )

    await record_activity(
        db,
        project_id=project_id,
        project_name=project["name"],
        actor_id=current_user["id"],
        actor_name=current_user["name"],
        actor_role="freelancer",
        action="budget_estimated",
        summary=(
            f"Calculated AI budget estimate: {result.currency}{result.cost_breakdown.recommended_budget:,.0f} "
            f"({result.parameter_analysis.project_complexity} · {result.parameter_analysis.estimated_development_hours} hrs)"
        ),
        metadata={
            "estimation_id": result.id,
            "client_budget_status": result.client_budget_comparison.status,
        },
    )

    return result
