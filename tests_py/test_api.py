from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.app import create_app


def test_health_endpoint_returns_ok(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_serves_python_hosted_ui(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "FundChat" in response.text
    assert "Supported Funds" in response.text
    assert "Answers are limited to these tracked funds." in response.text
    assert "Answers factual questions only for supported tracked funds." in response.text
    assert 'href="/assets/styles.css"' in response.text
    assert 'src="/assets/app.js"' in response.text


def test_ui_static_assets_are_served(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    script_response = client.get("/assets/app.js")
    style_response = client.get("/assets/styles.css")

    assert script_response.status_code == 200
    assert 'fetch("/chat"' in script_response.text
    assert "quickPromptTemplates" in script_response.text
    assert "state.selectedFundId" not in script_response.text
    assert "mobileFundSelect" not in script_response.text
    assert "data-fund-id" not in script_response.text
    assert "payload.selectedFundId = selectedFundId" in script_response.text
    assert style_response.status_code == 200
    assert ".app-shell" in style_response.text


def test_funds_endpoint_returns_active_tracked_funds(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    response = client.get("/funds")

    assert response.status_code == 200
    funds = response.json()["funds"]
    assert len(funds) == 12
    assert any(fund["id"] == "dsp-multicap-fund" for fund in funds)
    assert all(fund["status"] == "active" for fund in funds)
    assert {
        "id",
        "name",
        "aliases",
        "sourceType",
        "sourceUrl",
        "status",
    }.issubset(funds[0])


def test_api_openapi_uses_phase_5_response_models(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    response = client.get("/openapi.json")

    assert response.status_code == 200
    schemas = response.json()["components"]["schemas"]
    assert "HealthResponse" in schemas
    assert "FundsResponse" in schemas
    assert "FundResponse" in schemas
    assert "ChatRequest" in schemas
    assert "ChatResponse" in schemas


def test_funds_endpoint_returns_controlled_error_without_stack_trace(tmp_path):
    app = create_app(metadata_path=str(tmp_path / "missing.sqlite"))
    client = TestClient(app)

    response = client.get("/funds")

    assert response.status_code == 500
    assert response.json() == {"detail": "Unable to read fund metadata"}
