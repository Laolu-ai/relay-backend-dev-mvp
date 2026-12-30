from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Escalation, Shop, get_db, init_db
from app.shopify import shopify_graphql


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Relay MVP Backend", version="0.1.0", lifespan=lifespan)


def verify_internal_key(x_internal_api_key: str = Header(...)) -> None:
    if x_internal_api_key != settings.internal_api_key:
        raise HTTPException(status_code=403, detail="Invalid internal API key.")


def get_shop_token(db: Session, shop_domain: str) -> str:
    shop = db.get(Shop, shop_domain)
    if not shop:
        raise HTTPException(status_code=404, detail=f"Store '{shop_domain}' not connected.")
    return shop.access_token


# ---------- Request Schemas ----------

class OrderStatusRequest(BaseModel):
    shop_domain: str
    order_number: str
    email: str


class ProductSearchRequest(BaseModel):
    shop_domain: str
    query: str
    limit: int = Field(default=5, ge=1, le=20)


class ContentSearchRequest(BaseModel):
    shop_domain: str
    topic: str


class EscalationRequest(BaseModel):
    shop_domain: str
    customer_email: str
    reason: str
    summary: str


# ---------- Endpoints ----------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/internal/orders/status", dependencies=[Depends(verify_internal_key)])
async def order_status(body: OrderStatusRequest, db: Session = Depends(get_db)):
    token = get_shop_token(db, body.shop_domain)
    order_num = body.order_number.strip().lstrip("#")

    gql = """
    query GetOrder($searchQuery: String!) {
      orders(first: 1, query: $searchQuery) {
        nodes {
          name
          email
          displayFinancialStatus
          displayFulfillmentStatus
          totalPriceSet { shopMoney { amount currencyCode } }
          lineItems(first: 10) { nodes { title quantity } }
          fulfillments(first: 5) {
            trackingInfo(first: 5) { company number url }
          }
        }
      }
    }
    """
    data = await shopify_graphql(body.shop_domain, token, gql, {"searchQuery": f"name:#{order_num}"})
    orders = data.get("orders", {}).get("nodes", [])
    if not orders:
        raise HTTPException(status_code=404, detail=f"Order #{order_num} not found.")

    order = orders[0]
    if (order.get("email") or "").lower() != body.email.strip().lower():
        raise HTTPException(status_code=403, detail="Email does not match order.")

    tracking = [
        {"company": t.get("company"), "number": t.get("number"), "url": t.get("url")}
        for f in order.get("fulfillments", [])
        for t in f.get("trackingInfo", [])
    ]
    money = order["totalPriceSet"]["shopMoney"]

    return {
        "verified": True,
        "order_number": order["name"],
        "financial_status": order["displayFinancialStatus"],
        "fulfillment_status": order["displayFulfillmentStatus"],
        "total_price": money["amount"],
        "currency": money["currencyCode"],
        "items": [{"title": i["title"], "quantity": i["quantity"]} for i in order["lineItems"]["nodes"]],
        "tracking": tracking,
    }


@app.post("/internal/products/search", dependencies=[Depends(verify_internal_key)])
async def search_products(body: ProductSearchRequest, db: Session = Depends(get_db)):
    token = get_shop_token(db, body.shop_domain)

    gql = """
    query SearchProducts($first: Int!, $searchQuery: String!) {
      products(first: $first, query: $searchQuery) {
        nodes {
          title
          description
          onlineStoreUrl
          variants(first: 10) {
            nodes { title price availableForSale }
          }
        }
      }
    }
    """
    data = await shopify_graphql(
        body.shop_domain,
        token,
        gql,
        {"first": body.limit, "searchQuery": body.query},
    )
    products = data.get("products", {}).get("nodes", [])
    return {
        "products": [
            {
                "title": p["title"],
                "description": (p.get("description") or "")[:300],
                "url": p.get("onlineStoreUrl"),
                "variants": [
                    {
                        "title": v["title"],
                        "price": v["price"],
                        "available_for_sale": v["availableForSale"],
                    }
                    for v in p["variants"]["nodes"]
                ],
            }
            for p in products
        ]
    }


@app.post("/internal/content/search", dependencies=[Depends(verify_internal_key)])
async def search_content(body: ContentSearchRequest, db: Session = Depends(get_db)):
    token = get_shop_token(db, body.shop_domain)

    gql = """
    query SearchPages($searchQuery: String!) {
      pages(first: 3, query: $searchQuery) {
        nodes { title bodySummary }
      }
    }
    """
    data = await shopify_graphql(body.shop_domain, token, gql, {"searchQuery": body.topic})
    pages = data.get("pages", {}).get("nodes", [])
    return {
        "pages": [{"title": p["title"], "summary": p.get("bodySummary") or ""} for p in pages]
    }


@app.post("/internal/escalations", status_code=201, dependencies=[Depends(verify_internal_key)])
def create_escalation(body: EscalationRequest, db: Session = Depends(get_db)):
    ticket = Escalation(
        shop_domain=body.shop_domain,
        customer_email=body.customer_email,
        reason=body.reason,
        summary=body.summary,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return {"ticket_id": f"esc_{ticket.id}", "status": ticket.status}
