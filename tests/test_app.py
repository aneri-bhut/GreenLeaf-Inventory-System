import os
import tempfile
import pytest
from app import app
from database import create_tables, get_connection

@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret"
    with app.test_client() as client:
        yield client

def test_login_page(client):
    response = client.get("/login")
    assert response.status_code == 200

def test_unknown_route(client):
    assert client.get("/not-a-real-page").status_code == 404
