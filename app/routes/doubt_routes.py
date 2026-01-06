"""
Doubt/Q&A management routes for the E-Learning Platform
Handles user questions and admin responses
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Dict, Any, Optional
import asyncio

from app.dependencies.auth import get_current_user, get_current_admin_user
from app.core.logging import get_logger
from app.models.doubt import DoubtModel, DoubtStatus, QuestionCategory


logger = get_logger("doubt_routes")


router = APIRouter()


@router.post("/")
async def create_doubt(
    doubt_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Create doubt/question"""
    logger.info(f"Create doubt request by user: {current_user.get('uid')}")
    model = DoubtModel()
    doubt_id = await asyncio.to_thread(
        model.create_doubt,
        current_user.get("uid"),
        current_user.get("name", ""),
        current_user.get("email", ""),
        doubt_data.get("question_title", ""),
        doubt_data.get("question_content", ""),
        doubt_data.get("category", "general"),
        doubt_data.get("subcategory"),
        doubt_data.get("related_item_id"),
        doubt_data.get("related_item_type"),
        doubt_data.get("is_urgent", False),
        doubt_data.get("additional_data"),
    )
    return {"message": "Doubt created successfully", "doubt_id": doubt_id}


@router.get("/")
async def list_user_doubts(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """List user's doubts"""
    logger.info(f"List doubts request for user: {current_user.get('uid')}")
    model = DoubtModel()
    doubts = await asyncio.to_thread(model.list_user_doubts, current_user.get("uid"))
    return {"doubts": doubts}


@router.get("/all")
async def list_all_doubts(
    current_user: Dict[str, Any] = Depends(get_current_admin_user)
):
    """List all doubts (admin only)"""
    logger.info(f"Admin list all doubts requested by: {current_user.get('uid')}")
    model = DoubtModel()
    # Admin: return first page of doubts (no filters)
    res = await asyncio.to_thread(model.search_doubts)
    return {"doubts": res.get("doubts", []), "total_count": res.get("total_count", 0)}


@router.put("/{doubt_id}/reply")
async def reply_to_doubt(
    doubt_id: str,
    reply_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_admin_user)
):
    """Reply to doubt (admin only)"""
    logger.info(f"Reply to doubt {doubt_id} by admin: {current_user.get('uid')}")
    model = DoubtModel()
    response_id = await asyncio.to_thread(
        model.add_response,
        doubt_id,
        current_user.get("uid"),
        current_user.get("name", ""),
        reply_data.get("response_text", ""),
        reply_data.get("make_public", False),
    )
    return {"message": "Doubt replied successfully", "response_id": response_id}


@router.put("/{doubt_id}/moderate")
async def moderate_doubt(
    doubt_id: str,
    moderation_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_admin_user)
):
    """Moderate doubt (admin only)"""
    logger.info(f"Moderation request for doubt {doubt_id} by admin: {current_user.get('uid')}, action={moderation_data.get('action')}")
    # Placeholder: moderation actions (hide/unhide, change status)
    action = moderation_data.get("action")
    model = DoubtModel()
    if action == "hide":
        reason = moderation_data.get("reason")
        ok = await asyncio.to_thread(model.hide_doubt, doubt_id, current_user.get("uid"), reason)
        if not ok:
            raise HTTPException(status_code=404, detail="Doubt not found")
        return {"message": "Doubt hidden"}

    if action == "unhide":
        ok = await asyncio.to_thread(model.unhide_doubt, doubt_id, current_user.get("uid"))
        if not ok:
            raise HTTPException(status_code=404, detail="Doubt not found")
        return {"message": "Doubt unhidden"}

    if action == "set_status":
        status = moderation_data.get("status")
        if status not in [s.value for s in DoubtStatus]:
            raise HTTPException(status_code=400, detail="Invalid status")
        ok = await asyncio.to_thread(model.set_status, doubt_id, status)
        if not ok:
            raise HTTPException(status_code=404, detail="Doubt not found or invalid status")
        return {"message": f"Status set to {status}"}

    raise HTTPException(status_code=400, detail="Unknown moderation action")


@router.put("/{doubt_id}/assign")
async def assign_doubt(
    doubt_id: str,
    assign_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_admin_user),
):
    """Assign doubt to an admin (admin only)"""
    model = DoubtModel()
    success = await asyncio.to_thread(
        model.assign_doubt,
        doubt_id,
        current_user.get("uid"),
        assign_data.get("assigned_admin_uid"),
        assign_data.get("estimated_response_time"),
        assign_data.get("tags"),
    )
    if not success:
        raise HTTPException(status_code=404, detail="Doubt not found")
    return {"message": "Doubt assigned"}


@router.post("/{doubt_id}/vote")
async def vote_response(
    doubt_id: str,
    vote_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Vote on a response's helpfulness"""
    model = DoubtModel()
    response_index = int(vote_data.get("response_index", 0))
    is_helpful = bool(vote_data.get("is_helpful", True))
    voter_uid = current_user.get("uid")
    ok = await asyncio.to_thread(model.vote_response_helpful, doubt_id, response_index, voter_uid, is_helpful)
    if not ok:
        raise HTTPException(status_code=400, detail="Vote failed or already cast")
    return {"message": "Vote recorded"}


@router.put("/{doubt_id}/resolve")
async def resolve_doubt(
    doubt_id: str,
    data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_admin_user),
):
    """Mark doubt as resolved"""
    model = DoubtModel()
    ok = await asyncio.to_thread(model.mark_as_resolved, doubt_id, current_user.get("uid"), data.get("resolution_notes"))
    if not ok:
        raise HTTPException(status_code=404, detail="Doubt not found")
    return {"message": "Doubt marked as resolved"}


@router.put("/{doubt_id}/close")
async def close_doubt(
    doubt_id: str,
    data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_admin_user),
):
    """Close doubt (final)"""
    model = DoubtModel()
    ok = await asyncio.to_thread(model.close_doubt, doubt_id, current_user.get("uid"), data.get("close_reason"))
    if not ok:
        raise HTTPException(status_code=404, detail="Doubt not found")
    return {"message": "Doubt closed"}


@router.get("/search")
async def search_doubts(
    search_term: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    limit: int = Query(50),
    offset: int = Query(0),
    current_user: Dict[str, Any] = Depends(get_current_admin_user),
):
    """Search doubts (admin)"""
    model = DoubtModel()
    status_enum = None
    cat_enum = None
    if status:
        try:
            status_enum = DoubtStatus(status)
        except Exception:
            raise HTTPException(status_code=400, detail="invalid status")
    if category:
        try:
            cat_enum = QuestionCategory(category)
        except Exception:
            raise HTTPException(status_code=400, detail="invalid category")

    res = await asyncio.to_thread(model.search_doubts, search_term or "", "", status_enum, cat_enum, "", "", None, None, None, None, "created_at", "desc", limit, offset)
    return res


@router.get("/stats")
async def get_stats(current_user: Dict[str, Any] = Depends(get_current_admin_user)):
    model = DoubtModel()
    stats = await asyncio.to_thread(model.get_statistics)
    return stats
