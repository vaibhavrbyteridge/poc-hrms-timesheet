"""Tests for Mock Entra ID service."""
import sys
import os
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mock_entra.main import app

client = TestClient(app)


class TestEntraEndpoints:
    def test_root(self):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["service"] == "Mock Entra ID"

    def test_openid_configuration(self):
        response = client.get("/.well-known/openid-configuration")
        assert response.status_code == 200
        data = response.json()
        assert "authorization_endpoint" in data
        assert "token_endpoint" in data
        assert "userinfo_endpoint" in data

    def test_authorize(self):
        response = client.get("/oauth2/authorize", params={
            "client_id": "mock-client-id",
            "response_type": "code",
            "redirect_uri": "http://localhost:3000/auth/callback",
            "scope": "openid profile email",
        })
        assert response.status_code == 200
        data = response.json()
        assert "code" in data
        assert "redirect_uri" in data

    def test_token_exchange(self):
        # First get auth code
        auth_response = client.get("/oauth2/authorize", params={
            "client_id": "mock-client-id",
            "response_type": "code",
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        code = auth_response.json()["code"]

        # Exchange code for token
        token_response = client.post("/oauth2/token", data={
            "grant_type": "authorization_code",
            "client_id": "mock-client-id",
            "client_secret": "mock-client-secret",
            "code": code,
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        assert token_response.status_code == 200
        data = token_response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "Bearer"

    def test_userinfo(self):
        # Get a token first
        auth_response = client.get("/oauth2/authorize", params={
            "client_id": "mock-client-id",
            "response_type": "code",
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        code = auth_response.json()["code"]

        token_response = client.post("/oauth2/token", data={
            "grant_type": "authorization_code",
            "client_id": "mock-client-id",
            "code": code,
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        token = token_response.json()["access_token"]

        # Get user info
        response = client.get("/userinfo", headers={
            "Authorization": f"Bearer {token}",
        })
        assert response.status_code == 200
        data = response.json()
        assert "email" in data
        assert "name" in data

    def test_validate_token(self):
        # Get token
        auth_response = client.get("/oauth2/authorize", params={
            "client_id": "mock-client-id",
            "response_type": "code",
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        code = auth_response.json()["code"]

        token_response = client.post("/oauth2/token", data={
            "grant_type": "authorization_code",
            "client_id": "mock-client-id",
            "code": code,
            "redirect_uri": "http://localhost:3000/auth/callback",
        })
        token = token_response.json()["access_token"]

        # Validate
        response = client.post("/oauth2/validate", json={"token": token})
        assert response.status_code == 200
        assert response.json()["valid"] == True

    def test_validate_invalid_token(self):
        response = client.post("/oauth2/validate", json={"token": "invalid-token"})
        assert response.status_code == 200
        assert response.json()["valid"] == False

    def test_client_credentials(self):
        response = client.post("/oauth2/token", data={
            "grant_type": "client_credentials",
            "client_id": "mock-app-id",
            "client_secret": "mock-app-secret",
        })
        assert response.status_code == 200
        assert "access_token" in response.json()
