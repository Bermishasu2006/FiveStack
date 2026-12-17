from backend.app import create_app


def test_health_endpoint(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret",
        "DATABASE": str(tmp_path / "health.sqlite"),
    })

    client = app.test_client()

    response = client.get("/api/health")

    assert response.status_code == 200

    assert response.get_json() == {
        "success": True,
        "data": {
            "status": "ok"
        }
    }


def test_unknown_endpoint(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret",
        "DATABASE": str(tmp_path / "unknown.sqlite"),
    })

    client = app.test_client()

    response = client.get("/api/nonexistent")

    assert response.status_code == 404
    assert response.get_json() == {
        "success": False,
        "message": "The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again."
    }
