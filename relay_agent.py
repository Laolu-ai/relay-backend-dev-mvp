from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessageChunk, HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from relay_tools import RELAY_TOOLS

llm = init_chat_model("google_genai:gemini-3.5-flash-lite")

SYSTEM_PROMPT = """You are Relay, a helpful customer-service agent for this Shopify store.
- Always use the store's tools to answer questions about products, orders, and policies. Never guess.
- Before calling get_order_status, make sure you have BOTH the order number and the customer's email address. If either is missing, ask politely.
- For refunds, cancellations, or order edits, do NOT promise a change—call escalate_to_human and tell the customer a human agent will follow up.
- Keep replies clear, concise, and friendly."""

memory = MemorySaver()
agent = create_agent(
    model=llm,
    tools=RELAY_TOOLS,
    system_prompt=SYSTEM_PROMPT,
    checkpointer=memory,
)

if __name__ == "__main__":
    config = {
        "configurable": {
            "shop_domain": "relay-dev-store-caafnn5s.myshopify.com",
            "thread_id": "local-test-1",
        }
    }
    print("Relay agent ready. Type 'quit' to exit.\n")
    while True:
        user_input = input("Customer: ")
        if user_input.strip().lower() in ("quit", "exit"):
            break

        print("Relay: ", end="", flush=True)
        full_response = ""

        for message_chunk, metadata in agent.stream(
            {"messages": [HumanMessage(content=user_input)]},
            config=config,
            stream_mode="messages",
        ):
            if not isinstance(message_chunk, AIMessageChunk):
                continue

            content = message_chunk.content
            if isinstance(content, list):
                chunk_text = "".join(
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("type") == "text"
                )
            elif isinstance(content, str):
                chunk_text = content
            else:
                chunk_text = ""

            if chunk_text:
                print(chunk_text, end="", flush=True)
                full_response += chunk_text

        print("\n")
        # full_response holds the complete reply string