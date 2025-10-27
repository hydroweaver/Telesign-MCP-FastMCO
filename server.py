"""
FastMCP server exposing a Telesign PhoneID tool.

Requirements:
  pip install fastmcp httpx

Environment variables expected:
  TELESIGN_ID     -> your Telesign customer ID
  TELESIGN_TOKEN  -> your Telesign API token

Run locally (STDIO transport):
  fastmcp run telesign_phoneid_fastmcp.py

Run as HTTP server (optional):
  python telesign_phoneid_fastmcp.py  # defaults to stdio
  # or
  # from a shell: FASTMCP_TRANSPORT=http python telesign_phoneid_fastmcp.py
"""
from __future__ import annotations

import os
from typing import Any, Dict

from dotenv import load_dotenv

import httpx
from fastmcp import FastMCP


# Load variables from a local .env file if present
load_dotenv()

mcp = FastMCP("telesign_phoneid")


@mcp.tool
async def get_phone_id(phoneNumber: str) -> Dict[str, Any]:
    """Retrieve PhoneID information from Telesign for a given phone number.

    Args:
        phoneNumber: The target phone number in E.164 format, e.g. "+14155550123".

    Returns:
        The JSON response from Telesign's PhoneID API, or an object with an
        "error" field describing what went wrong.
    """
    # Read credentials from environment
    username = os.getenv("TELESIGN_ID")
    password = os.getenv("TELESIGN_TOKEN")

    if not username or not password:
        return {
            "error": (
                "Missing credentials: set TELESIGN_ID and TELESIGN_TOKEN in the environment."
            )
        }

    url = f"https://rest-ww.telesign.com/v1/phoneid/{phoneNumber}"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
            # httpx will add the proper Basic Auth header when auth=(user, pass)
            resp = await client.post(
                url,
                headers={
                    "accept": "application/json",
                    "content-type": "application/json",
                },
                json={},
                auth=(username, password),
            )

        # Raise for non-2xx and capture response body for clearer errors
        if resp.status_code // 100 != 2:
            # Try to parse JSON error, fall back to text
            try:
                err_payload = resp.json()
            except Exception:
                err_payload = {"status": resp.status_code, "body": resp.text[:2000]}
            return {
                "error": "Telesign PhoneID request failed",
                "status": resp.status_code,
                "details": err_payload,
            }

        return resp.json()

    except httpx.RequestError as e:
        return {"error": f"Network error while calling Telesign: {e.__class__.__name__}: {e}"}
    except Exception as e:  # final catch-all to avoid crashing the MCP tool
        return {"error": f"Unexpected error: {e.__class__.__name__}: {e}"}


if __name__ == "__main__":
    """Run the server.
    Transports:
      - stdio (default)
      - http   (non-streaming HTTP)
      - sse    (streaming over HTTP via Server-Sent Events)  <-- use this for streamable HTTP
    Configure by setting FASTMCP_TRANSPORT to one of the above.
    """
    transport = os.getenv("FASTMCP_TRANSPORT").lower()
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    if transport == "http":
        mcp.run(transport="http", host=host, port=port, path=os.getenv("FASTMCP_PATH", "/mcp"))
    elif transport == "sse":
        mcp.run(transport="sse", host=host, port=port)
    else:
        mcp.run()  # stdio
