"""Authentication and server-side role authorization helpers."""

from functools import wraps

from flask import g, jsonify, session

from backend.database import get_db


def public_user(user):
    """Serialize only fields safe for the authenticated user's client."""
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "department_id": user["department_id"],
        "department_name": user["department_name"],
    }


def load_current_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.current_user = None
        return None

    user = get_db().execute(
        """SELECT u.id, u.name, u.email, u.role, u.department_id,
                  d.name AS department_name
           FROM users AS u
           LEFT JOIN departments AS d ON d.id = u.department_id
           WHERE u.id = ?""",
        (user_id,),
    ).fetchone()
    g.current_user = user
    if user is None:
        session.clear()
    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = load_current_user()
        if user is None:
            return jsonify({"success": False, "message": "Authentication required."}), 401
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorate(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.current_user["role"] not in roles:
                return jsonify({"success": False, "message": "You do not have permission to perform this action."}), 403
            return view(*args, **kwargs)
        return wrapped
    return decorate
