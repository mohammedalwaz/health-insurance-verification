"""Check local database configuration and read-only service availability."""
from urllib.parse import urlparse
from pathlib import Path
import re
import socket

import httpx
from supabase import ClientOptions, create_client
from app.config import Settings


def safe_error_fields(response):
    """Only display recognized messages; arbitrary server text may contain secrets."""
    try:
        payload = response.json()
    except (ValueError, UnicodeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    code = payload.get("code")
    if not isinstance(code, str) or not re.fullmatch(r"(?:PGRST\d{3}|[A-Z0-9]{5})", code):
        code = None
    message = payload.get("message") or payload.get("error")
    known = (
        r"Could not find the table ['\"](?:public\.)?treatments['\"] in the schema cache",
        r'relation "(?:public\.)?treatments" does not exist',
        r"permission denied for (?:table|schema) (?:public|treatments)",
        r"Invalid API key",
        r"JWT expired",
        r"Internal Server Error",
    )
    safe_message = message if isinstance(message, str) and any(
        re.fullmatch(pattern, message, re.IGNORECASE) for pattern in known
    ) else None
    return code, safe_message


def connection_detail(exc):
    seen = set()
    current = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, socket.gaierror):
            return "DNS name resolution failed."
        if isinstance(current, ConnectionRefusedError):
            return "The remote connection was refused."
        current = current.__cause__ or current.__context__
    return "The connection could not be established."


def main():
    settings = Settings(_env_file=Path(__file__).with_name(".env"))
    missing = [name for name, value in (
        ("SUPABASE_URL", settings.supabase_url), ("SUPABASE_KEY", settings.supabase_key)
    ) if not value]
    if missing:
        print("Missing configuration: " + ", ".join(missing))
        return 2
    host = urlparse(settings.supabase_url).hostname
    if not host:
        print("SUPABASE_URL is not a valid URL.")
        return 2
    if host != "tjfuxjormdxrcjigwfdu.supabase.co":
        print("URL differs from the previously specified project host. Check your project URL.")
    try:
        client = create_client(settings.supabase_url, settings.supabase_key,
                               options=ClientOptions(postgrest_client_timeout=5))
        # The SDK session retains the response status that execute() can omit
        # when it raises an APIError. Request zero rows and no private data.
        response = client.postgrest.session.get("treatments", params={"select": "id", "limit": "0"})
    except httpx.TimeoutException:
        print("HTTP status: unavailable")
        print("Connection error: request timed out.")
        return 1
    except httpx.TransportError as exc:
        print("HTTP status: unavailable")
        print("Connection error: " + type(exc).__name__ + ". " + connection_detail(exc))
        return 1
    except Exception as exc:
        print("Could not make read-only request: " + type(exc).__name__)
        return 1
    print("HTTP status: " + str(response.status_code))
    if not response.is_success:
        code, message = safe_error_fields(response)
        print("Error code: " + (code or "unavailable"))
        if message:
            print("Message: " + message)
        else:
            print("Message withheld because it may contain sensitive information.")
        if code in ("PGRST205", "42P01"):
            print("The treatments table was not found in the API schema.")
        else:
            print("The treatments read-only request was not accepted.")
        return 1
    print("Treatments table is available for a read-only request.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
