import httpx
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig

BACKEND_URL = "http://127.0.0.1:8000"
INTERNAL_API_KEY = "relay-local-dev-123"


def _post(path: str, payload: dict) -> dict:
    resp = httpx.post(
        f"{BACKEND_URL}{path}",
        headers={"X-Internal-API-Key": INTERNAL_API_KEY},
        json=payload,
        timeout=15.0,
    )
    if resp.status_code >= 400:
        return {"error": resp.json().get("detail", resp.text)}
    return resp.json()


@tool
def search_products(query: str, config: RunnableConfig) -> dict:
    """Search the store's product catalog by keyword to check prices, variants, and availability.
    Pass an empty string "" to list all products in the store."""
    shop_domain = config["configurable"]["shop_domain"]
    clean_query = "" if query.strip().lower() in ("all", "products", "all products", "snowboards", "items", "*") else query
    print(f"[TOOL] search_products called with query={query!r} -> clean_query={clean_query!r}")
    res = _post(
        "/internal/products/search",
        {"shop_domain": shop_domain, "query": clean_query, "limit": 5},
    )
    print(f"[TOOL] search_products returned: {len(res.get('products', []))} products | raw error={res.get('error')}")
    return res

@tool
def get_order_status(order_number: str, email: str, config: RunnableConfig) -> dict:
    """Look up an order's status, items, and tracking info. Requires BOTH order_number and customer email."""
    shop_domain = config["configurable"]["shop_domain"]
    return _post(
        "/internal/orders/status",
        {"shop_domain": shop_domain, "order_number": order_number, "email": email},
    )


@tool
def search_store_content(topic: str, config: RunnableConfig) -> dict:
    """Search store pages and policies (shipping, returns, FAQs, sizing guides)."""
    shop_domain = config["configurable"]["shop_domain"]
    return _post(
        "/internal/content/search",
        {"shop_domain": shop_domain, "topic": topic},
    )


@tool
def escalate_to_human(customer_email: str, reason: str, summary: str, config: RunnableConfig) -> dict:
    """Log an escalation ticket for a human agent (use for refunds, cancellations, or order edits)."""
    shop_domain = config["configurable"]["shop_domain"]
    return _post(
        "/internal/escalations",
        {
            "shop_domain": shop_domain,
            "customer_email": customer_email,
            "reason": reason,
            "summary": summary,
        },
    )


RELAY_TOOLS = [search_products, get_order_status, search_store_content, escalate_to_human]