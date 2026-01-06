from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from google.cloud import firestore as gc_firestore

from app.core.firebase import get_db
from app.core.logging import get_logger

logger = get_logger("doubt_model")


class DoubtStatus(str, Enum):
    PENDING = "pending"
    ANSWERED = "answered"
    HIDDEN = "hidden"
    RESOLVED = "resolved"
    CLOSED = "closed"


class QuestionCategory(str, Enum):
    GENERAL = "general"
    TECHNICAL = "technical"
    BILLING = "billing"
    ACCOUNT = "account"


class DoubtModel:
    COLLECTION_NAME = "doubts"

    def __init__(self):
        self.db = get_db()
        self.collection = self.db.collection(self.COLLECTION_NAME)

    def create_doubt(
        self,
        user_uid: str,
        user_name: str,
        user_email: str,
        question_title: str,
        question_content: str,
        category: str = QuestionCategory.GENERAL.value,
        subcategory: Optional[str] = None,
        related_item_id: Optional[str] = None,
        related_item_type: Optional[str] = None,
        is_urgent: bool = False,
        additional_data: Optional[Dict[str, Any]] = None,
    ) -> str:
        now = datetime.utcnow().isoformat() + "Z"
        data = {
            "user_uid": user_uid,
            "user_info": {"name": user_name, "email": user_email},
            "question_title": question_title,
            "question_content": question_content,
            "category": category,
            "subcategory": subcategory,
            "related_item_id": related_item_id,
            "related_item_type": related_item_type,
            "status": DoubtStatus.PENDING.value,
            "is_urgent": is_urgent,
            "responses": [],
            "assignment": {},
            "helpful_votes": 0,
            "unhelpful_votes": 0,
            "created_at": now,
            "updated_at": now,
        }

        if additional_data:
            data.update(additional_data)

        doc_ref = self.collection.document()
        data["doubt_id"] = doc_ref.id
        logger.info("Creating doubt", extra={"doubt_id": doc_ref.id, "user_uid": user_uid, "title": question_title})
        doc_ref.set(data)
        logger.info(f"Doubt {doc_ref.id} created")
        return doc_ref.id

    def list_user_doubts(self, user_uid: str, limit: int = 50) -> List[Dict[str, Any]]:
        query = self.collection.where("user_uid", "==", user_uid).limit(limit)
        docs = query.get()
        results: List[Dict[str, Any]] = []
        for doc in docs:
            d = doc.to_dict()
            d["doubt_id"] = doc.id
            results.append(d)
        return results

    def get_doubt(self, doubt_id: str) -> Optional[Dict[str, Any]]:
        doc = self.collection.document(doubt_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        data["doubt_id"] = doc.id
        return data

    def add_response(self, doubt_id: str, admin_uid: str, admin_name: str, response_text: str, make_public: bool = False) -> str:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            raise ValueError("Doubt not found")
        data = doc.to_dict()
        responses = data.get("responses", [])
        resp = {
            "response_id": f"resp_{int(datetime.utcnow().timestamp())}",
            "admin_uid": admin_uid,
            "admin_name": admin_name,
            "response_text": response_text,
            "response_type": "answer",
            "helpful_votes": 0,
            "unhelpful_votes": 0,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        logger.info(f"Adding response to doubt {doubt_id}", extra={"admin_uid": admin_uid})
        responses.append(resp)
        updates = {"responses": responses, "updated_at": datetime.utcnow().isoformat() + "Z"}
        if make_public:
            updates["status"] = DoubtStatus.ANSWERED.value
        doc_ref.update(updates)
        logger.info(f"Response {resp['response_id']} added to doubt {doubt_id}")
        return resp["response_id"]

    def assign_doubt(
        self,
        doubt_id: str,
        admin_uid: str,
        assigned_admin_uid: str,
        estimated_response_time: Optional[int] = None,
        tags: Optional[List[str]] = None,
    ) -> bool:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            logger.warning(f"Attempted to assign non-existing doubt {doubt_id}")
            return False

        updates = {
            "assignment": {
                "assigned_to": assigned_admin_uid,
                "assigned_by": admin_uid,
                "assigned_at": datetime.utcnow().isoformat() + "Z",
                "priority": {"level": "medium", "reasons": [], "auto_assigned": True},
                "estimated_response_time": estimated_response_time,
                "tags": tags or [],
            },
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        logger.info(f"Assigning doubt {doubt_id} to {assigned_admin_uid}")
        doc_ref.update(updates)
        return True

    def vote_response_helpful(self, doubt_id: str, response_index: int, voter_uid: str, is_helpful: bool) -> bool:
        # prevent double voting by using doc id composed of response_index and voter
        votes_coll = self.collection.document(doubt_id).collection("response_votes")
        vote_doc = votes_coll.document(f"{response_index}_{voter_uid}").get()
        if vote_doc.exists:
            logger.debug(f"Duplicate vote prevented for {voter_uid} on response {response_index} of {doubt_id}")
            return False
        vote_data = {"response_index": response_index, "is_helpful": is_helpful, "voted_at": datetime.utcnow().isoformat() + "Z"}
        votes_coll.document(f"{response_index}_{voter_uid}").set(vote_data)

        # update counters in the response
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False
        data = doc.to_dict()
        responses = data.get("responses", [])
        if 0 <= response_index < len(responses):
            key = "helpful_votes" if is_helpful else "unhelpful_votes"
            responses[response_index][key] = responses[response_index].get(key, 0) + 1
            responses[response_index]["updated_at"] = datetime.utcnow().isoformat() + "Z"
            doc_ref.update({"responses": responses, "updated_at": datetime.utcnow().isoformat() + "Z"})
            logger.info(f"Vote recorded for doubt {doubt_id}, response {response_index}, voter {voter_uid}")
            return True

        return False

    def mark_as_resolved(self, doubt_id: str, admin_uid: str, resolution_notes: Optional[str] = None) -> bool:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False
        updates = {
            "status": DoubtStatus.RESOLVED.value,
            "is_resolved": True,
            "resolved_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        if resolution_notes:
            updates["resolution_notes"] = resolution_notes
        doc_ref.update(updates)
        logger.info(f"Doubt {doubt_id} marked as resolved by {admin_uid}")
        return True

    def set_status(self, doubt_id: str, status: str) -> bool:
        if status not in [s.value for s in DoubtStatus]:
            logger.warning(f"Attempted to set invalid status '{status}' on {doubt_id}")
            return False
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False
        updates = {"status": status, "updated_at": datetime.utcnow().isoformat() + "Z"}
        doc_ref.update(updates)
        logger.info(f"Status for doubt {doubt_id} set to {status}")
        return True

    def hide_doubt(self, doubt_id: str, admin_uid: str, reason: Optional[str] = None) -> bool:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            logger.warning(f"Attempted to hide non-existing doubt {doubt_id}")
            return False
        data = doc.to_dict()
        prev_status = data.get("status", DoubtStatus.PENDING.value)
        updates = {
            "previous_status": prev_status,
            "status": DoubtStatus.HIDDEN.value,
            "is_hidden": True,
            "hidden_by": admin_uid,
            "hidden_reason": reason or "",
            "hidden_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        doc_ref.update(updates)
        logger.info(f"Doubt {doubt_id} hidden by {admin_uid}")
        return True

    def unhide_doubt(self, doubt_id: str, admin_uid: str) -> bool:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            logger.warning(f"Attempted to unhide non-existing doubt {doubt_id}")
            return False
        data = doc.to_dict()
        prev_status = data.get("previous_status") or DoubtStatus.PENDING.value
        updates = {
            "status": prev_status,
            "is_hidden": False,
            "unhidden_by": admin_uid,
            "unhidden_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        # remove previous_status and hidden_reason fields if present
        try:
            doc_ref.update(updates)
            # Firestore doesn't support deleting keys via update easily here; set to None to indicate removal
            doc_ref.update({"previous_status": gc_firestore.DELETE_FIELD})
            doc_ref.update({"hidden_reason": gc_firestore.DELETE_FIELD})
        except Exception:
            # Fallback: attempt to set to empty values
            doc_ref.update({"previous_status": None, "hidden_reason": None})

        logger.info(f"Doubt {doubt_id} unhidden by {admin_uid}")
        return True

    def close_doubt(self, doubt_id: str, admin_uid: str, close_reason: Optional[str] = None) -> bool:
        doc_ref = self.collection.document(doubt_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False
        updates = {
            "status": DoubtStatus.CLOSED.value,
            "is_closed": True,
            "closed_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        if close_reason:
            updates["close_reason"] = close_reason
        doc_ref.update(updates)
        logger.info(f"Doubt {doubt_id} closed by {admin_uid}")
        return True

    def search_doubts(
        self,
        search_term: str = "",
        user_uid: str = "",
        status: Optional[DoubtStatus] = None,
        category: Optional[QuestionCategory] = None,
        priority_level: str = "",
        related_item_id: str = "",
        is_urgent: Optional[bool] = None,
        is_resolved: Optional[bool] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        assigned_to: str = "",
        sort_by: str = "created_at",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        query = self.collection

        if user_uid:
            query = query.where("user_uid", "==", user_uid)

        if status:
            query = query.where("status", "==", status.value)

        if category:
            query = query.where("category", "==", category.value)

        if priority_level:
            query = query.where("assignment.priority.level", "==", priority_level)

        if related_item_id:
            query = query.where("related_item_id", "==", related_item_id)

        if is_urgent is not None:
            query = query.where("is_urgent", "==", is_urgent)

        if is_resolved is not None:
            query = query.where("is_resolved", "==", is_resolved)

        if assigned_to:
            query = query.where("assignment.assigned_to", "==", assigned_to)

        if start_date:
            query = query.where("created_at", ">=", start_date.isoformat() + "Z")

        if end_date:
            query = query.where("created_at", "<=", end_date.isoformat() + "Z")

        direction = gc_firestore.Query.DESCENDING if sort_order.lower() == "desc" else gc_firestore.Query.ASCENDING
        query = query.order_by(sort_by, direction=direction)

        if offset > 0:
            docs = query.offset(offset).limit(limit).get()
        else:
            docs = query.limit(limit).get()

        doubts_list: List[Dict[str, Any]] = []
        for doc in docs:
            doubt_data = doc.to_dict()
            doubt_data["doubt_id"] = doc.id
            if search_term:
                search_fields = [
                    doubt_data.get("question_title", ""),
                    doubt_data.get("question_content", ""),
                    doubt_data.get("user_info", {}).get("name", ""),
                ]
                if not any(search_term.lower() in (field or "").lower() for field in search_fields):
                    continue
            doubts_list.append(doubt_data)

        # Count total matches (simple approach - may be expensive for large collections)
        count_query = self.collection
        if status:
            count_query = count_query.where("status", "==", status.value)
        if category:
            count_query = count_query.where("category", "==", category.value)
        total_count = len(count_query.get())

        logger.info(f"Search returned {len(doubts_list)} items (total_count={total_count})")
        return {"doubts": doubts_list, "total_count": total_count, "has_more": (offset + limit) < total_count, "limit": limit, "offset": offset}

    def get_statistics(self, admin_uid: Optional[str] = None) -> Dict[str, Any]:
        query = self.collection
        if admin_uid:
            query = query.where("assignment.assigned_to", "==", admin_uid)
        docs = query.get()

        stats = {
            "total_doubts": 0,
            "pending_doubts": 0,
            "resolved_doubts": 0,
            "closed_doubts": 0,
            "urgent_doubts": 0,
            "avg_response_time": 0.0,
            "avg_resolution_time": 0.0,
            "category_breakdown": {},
            "priority_breakdown": {},
            "assigned_to_breakdown": {},
        }

        response_times: List[float] = []
        resolution_times: List[float] = []

        for doc in docs:
            doubt_data = doc.to_dict()
            stats["total_doubts"] += 1

            status = doubt_data.get("status", "")
            if status == DoubtStatus.PENDING.value:
                stats["pending_doubts"] += 1
            elif status == DoubtStatus.RESOLVED.value:
                stats["resolved_doubts"] += 1
            elif status == DoubtStatus.CLOSED.value:
                stats["closed_doubts"] += 1

            if doubt_data.get("is_urgent", False):
                stats["urgent_doubts"] += 1

            category = doubt_data.get("category", QuestionCategory.GENERAL.value)
            stats["category_breakdown"][category] = stats["category_breakdown"].get(category, 0) + 1

            priority_level = doubt_data.get("assignment", {}).get("priority", {}).get("level", "medium")
            stats["priority_breakdown"][priority_level] = stats["priority_breakdown"].get(priority_level, 0) + 1

            assigned_to = doubt_data.get("assignment", {}).get("assigned_to", "unassigned")
            stats["assigned_to_breakdown"][assigned_to] = stats["assigned_to_breakdown"].get(assigned_to, 0) + 1

            created_at = doubt_data.get("created_at")
            first_response_at = doubt_data.get("first_response_at")
            resolved_at = doubt_data.get("resolved_at")

            if created_at:
                created_time = self._parse_datetime(created_at)
                if first_response_at:
                    first_response_time = self._parse_datetime(first_response_at)
                    if created_time and first_response_time:
                        response_times.append((first_response_time - created_time).total_seconds() / 3600)
                if resolved_at:
                    resolved_time = self._parse_datetime(resolved_at)
                    if created_time and resolved_time:
                        resolution_times.append((resolved_time - created_time).total_seconds() / 3600)

        if response_times:
            stats["avg_response_time"] = round(sum(response_times) / len(response_times), 2)
        if resolution_times:
            stats["avg_resolution_time"] = round(sum(resolution_times) / len(resolution_times), 2)

        logger.info(f"Computed statistics: total={stats['total_doubts']}")
        return stats

    def _parse_datetime(self, datetime_str: str) -> Optional[datetime]:
        try:
            return datetime.fromisoformat(datetime_str.replace("Z", "+00:00"))
        except Exception:
            return None
