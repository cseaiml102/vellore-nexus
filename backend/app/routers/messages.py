from fastapi import APIRouter, Depends, HTTPException
from ..database import atomic_write, db_session
from ..models.schemas import MessageSendRequest
from ..security import get_current_user, sanitize_text

router = APIRouter(prefix="/api/v1", tags=["messages_notifications"])


@router.get("/messages/conversations")
def list_conversations(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.context_type, c.project_id, c.is_request_accepted, c.created_at,
                   (SELECT m.body FROM messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_message,
                   (SELECT m.created_at FROM messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_message_at
            FROM conversations c
            JOIN conversation_participants cp ON cp.conversation_id = c.id
            WHERE cp.user_id = ?
            ORDER BY COALESCE(last_message_at, c.created_at) DESC
            """,
            (user["id"],),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            parts = conn.execute(
                """
                SELECT u.id, u.full_name, u.role, sc.code AS school_code
                FROM conversation_participants cp
                JOIN users u ON u.id = cp.user_id
                LEFT JOIN institutional_identities ii ON ii.user_id = u.id
                LEFT JOIN academic_schools sc ON sc.id = ii.school_id
                WHERE cp.conversation_id = ? AND cp.user_id != ?
                """,
                (r["id"], user["id"]),
            ).fetchall()
            d["other_participants"] = [dict(p) for p in parts]
            out.append(d)
    return {"items": out}


@router.get("/messages/conversations/{conversation_id}")
def get_conversation_messages(conversation_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        part = conn.execute(
            "SELECT 1 FROM conversation_participants WHERE conversation_id = ? AND user_id = ?",
            (conversation_id, user["id"]),
        ).fetchone()
        if not part:
            raise HTTPException(status_code=403, detail="Not a participant in this conversation.")
        msgs = conn.execute(
            """
            SELECT m.*, u.full_name AS sender_name
            FROM messages m JOIN users u ON u.id = m.sender_id
            WHERE m.conversation_id = ? ORDER BY m.id ASC
            """,
            (conversation_id,),
        ).fetchall()
        with atomic_write(conn):
            conn.execute(
                "UPDATE messages SET is_read = 1 WHERE conversation_id = ? AND sender_id != ?",
                (conversation_id, user["id"]),
            )
    return {"items": [dict(m) for m in msgs]}


@router.post("/messages/send", status_code=201)
def send_message(payload: MessageSendRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        conv_id = payload.conversation_id
        if not conv_id:
            if not payload.recipient_id or payload.recipient_id == user["id"]:
                raise HTTPException(status_code=400, detail="Valid recipient_id is required.")
            # Check blocking
            blocked = conn.execute(
                "SELECT 1 FROM user_blocks WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
                (payload.recipient_id, user["id"], user["id"], payload.recipient_id),
            ).fetchone()
            if blocked:
                raise HTTPException(status_code=403, detail="Messaging is blocked between these accounts.")
            # Check privacy setting
            sp = conn.execute("SELECT allow_direct_messages FROM student_profiles WHERE user_id = ?", (payload.recipient_id,)).fetchone()
            dm_pref = sp["allow_direct_messages"] if sp else "EVERYONE_VERIFIED"
            if dm_pref == "TEAM_ONLY":
                shared = conn.execute(
                    """
                    SELECT 1 FROM team_memberships a
                    JOIN team_memberships b ON a.project_id = b.project_id
                    WHERE a.user_id = ? AND b.user_id = ? AND a.status = 'ACTIVE' AND b.status = 'ACTIVE'
                    """,
                    (user["id"], payload.recipient_id),
                ).fetchone()
                if not shared:
                    raise HTTPException(status_code=403, detail="This user only accepts messages from active teammates.")

            existing = conn.execute(
                """
                SELECT cp1.conversation_id FROM conversation_participants cp1
                JOIN conversation_participants cp2 ON cp1.conversation_id = cp2.conversation_id
                JOIN conversations c ON c.id = cp1.conversation_id
                WHERE cp1.user_id = ? AND cp2.user_id = ? AND c.context_type = 'DIRECT'
                """,
                (user["id"], payload.recipient_id),
            ).fetchone()
            with atomic_write(conn):
                if existing:
                    conv_id = existing["conversation_id"]
                else:
                    accepted = 0 if dm_pref == "REQUESTS_ONLY" else 1
                    cur = conn.execute(
                        "INSERT INTO conversations (context_type, project_id, is_request_accepted) VALUES ('DIRECT', ?, ?)",
                        (payload.project_id, accepted),
                    )
                    conv_id = cur.lastrowid
                    conn.execute("INSERT INTO conversation_participants (conversation_id, user_id) VALUES (?, ?)", (conv_id, user["id"]))
                    conn.execute("INSERT INTO conversation_participants (conversation_id, user_id) VALUES (?, ?)", (conv_id, payload.recipient_id))
                mcur = conn.execute(
                    "INSERT INTO messages (conversation_id, sender_id, body) VALUES (?, ?, ?)",
                    (conv_id, user["id"], sanitize_text(payload.body, 2000)),
                )
                conn.execute(
                    "INSERT INTO notifications (user_id, category, title, body, link_url) VALUES (?, 'MESSAGE', ?, ?, '#/messages')",
                    (payload.recipient_id, f"New message from {user['full_name']}", sanitize_text(payload.body[:120], 140)),
                )
            return {"conversation_id": conv_id, "message_id": mcur.lastrowid}

        part = conn.execute(
            "SELECT 1 FROM conversation_participants WHERE conversation_id = ? AND user_id = ?",
            (conv_id, user["id"]),
        ).fetchone()
        if not part:
            raise HTTPException(status_code=403, detail="Not a participant in this conversation.")
        with atomic_write(conn):
            mcur = conn.execute(
                "INSERT INTO messages (conversation_id, sender_id, body) VALUES (?, ?, ?)",
                (conv_id, user["id"], sanitize_text(payload.body, 2000)),
            )
    return {"conversation_id": conv_id, "message_id": mcur.lastrowid}


@router.post("/users/{target_user_id}/block")
def block_user(target_user_id: int, user: dict = Depends(get_current_user)):
    if target_user_id == user["id"]:
        raise HTTPException(status_code=400, detail="Cannot block yourself.")
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute("INSERT OR IGNORE INTO user_blocks (blocker_id, blocked_id) VALUES (?, ?)", (user["id"], target_user_id))
    return {"blocked": True}


@router.get("/notifications")
def list_notifications(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (user["id"],),
        ).fetchall()
        unread = sum(1 for r in rows if not r["is_read"])
    return {"unread_count": unread, "items": [dict(r) for r in rows]}


@router.post("/notifications/mark-all-read")
def mark_all_read(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    return {"ok": True}


@router.get("/notifications/preferences")
def get_notification_prefs(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM notification_preferences WHERE user_id = ?", (user["id"],)).fetchone()
    return dict(row) if row else {}


@router.put("/notifications/preferences")
def update_notification_prefs(
    application_updates: bool = True,
    team_invitations: bool = True,
    project_recommendations: bool = True,
    deadline_reminders: bool = True,
    faculty_announcements: bool = True,
    email_digest_frequency: str = "WEEKLY",
    user: dict = Depends(get_current_user),
):
    freq = email_digest_frequency.upper()
    if freq not in ("OFF", "DAILY", "WEEKLY"):
        raise HTTPException(status_code=400, detail="Invalid digest frequency.")
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                """
                UPDATE notification_preferences
                SET application_updates = ?, team_invitations = ?, project_recommendations = ?,
                    deadline_reminders = ?, faculty_announcements = ?, email_digest_frequency = ?
                WHERE user_id = ?
                """,
                (
                    1 if application_updates else 0,
                    1 if team_invitations else 0,
                    1 if project_recommendations else 0,
                    1 if deadline_reminders else 0,
                    1 if faculty_announcements else 0,
                    freq,
                    user["id"],
                ),
            )
    return {"updated": True}
