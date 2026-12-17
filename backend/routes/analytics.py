"""Central-administrator analytics, heatmap, and cluster endpoints."""

from flask import Blueprint, jsonify, make_response

from backend.services.analytics import analytics_payload, cluster_complaints, heatmap_points
from backend.services.auth import roles_required


bp = Blueprint("analytics", __name__, url_prefix="/api/admin")


@bp.get("/analytics")
@roles_required("central_admin")
def analytics():
    return jsonify({"success": True, "data": analytics_payload()}), 200


@bp.get("/heatmap")
@roles_required("central_admin")
def heatmap():
    return jsonify({"success": True, "data": heatmap_points()}), 200


@bp.get("/clusters")
@roles_required("central_admin")
def clusters():
    available, result = cluster_complaints()
    response = make_response(jsonify({"success": True, "data": result}), 200)
    response.headers["X-CivicPulse-Clustering-Available"] = "true" if available else "false"
    return response
