from typing import Any
import httpx
from fastapi import HTTPException
from app.config import settings


async def shopify_graphql(
    shop_domain: str,
    access_token: str,
    query: str,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    url = f"https://{shop_domain}/admin/api/{settings.shopify_api_version}/graphql.json"
    headers = {
        "X-Shopify-Access-Token": access_token,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={"query": query, "variables": variables or {}},
            )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Shopify network error: {exc}")

    if resp.status_code == 401:
        raise HTTPException(status_code=401, detail="Invalid or expired Shopify access token.")
    if resp.status_code == 429:
        raise HTTPException(status_code=429, detail="Shopify rate limit exceeded. Retry shortly.")
    if resp.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Shopify API error ({resp.status_code}).")

    payload = resp.json()
    if "errors" in payload:
        raise HTTPException(status_code=502, detail=f"Shopify GraphQL error: {payload['errors']}")
    return payload.get("data", {})
