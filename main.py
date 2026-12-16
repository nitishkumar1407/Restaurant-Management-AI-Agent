import json
import operator
import os
import random
import uuid
from typing import Annotated, Literal, TypedDict

from dotenv import load_dotenv
from groq import Groq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from menu import STOCK as MENU


COOK_SUCCESS_PROBABILITY = 0.60
SERVE_SUCCESS_PROBABILITY = 0.60
COOK_RANDOM = random.random
SERVE_RANDOM = random.random


class RestaurantState(TypedDict, total=False):
    messages: Annotated[list[str], operator.add]
    user_input: str
    dish_name: str
    required_quantity: int
    available_quantity: str
    status: str
    order_retry_attempts: int
    cook_retry_attempts: int
    serve_retry_attempts: int
    user_choice: str
    final_result: str
    reserved: int


load_dotenv()
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY")) if os.getenv("GROQ_API_KEY") else None


def llm_extract_order(user_input: str) -> dict:
    if groq_client is None:
        raise RuntimeError("GROQ_API_KEY is missing from the environment.")

    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a restaurant ordering parser, not a general-purpose assistant. "
                    "Extract exactly one dish and its positive integer quantity from the user. "
                    f"Menu: {', '.join(MENU)}. Use the exact menu name when the user means that dish; "
                    "otherwise keep the user's dish name. "
                    "Return only valid JSON with keys dish_name and required_quantity. "
                    "If the input is unrelated to placing a food order or has no valid dish and "
                    "quantity, set dish_name to null and required_quantity to 0."
                ),
            },
            {"role": "user", "content": user_input},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content or "{}"
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return {"dish_name": None, "required_quantity": 0}

    dish_name = parsed.get("dish_name")
    quantity = parsed.get("required_quantity")
    if not isinstance(dish_name, str) or not isinstance(quantity, int) or quantity <= 0:
        return {"dish_name": None, "required_quantity": 0}
    return {"dish_name": dish_name.strip(), "required_quantity": quantity}


def extract_order(state: RestaurantState) -> dict:
    user_input = state["user_input"]
    extracted = llm_extract_order(user_input)
    dish_name = extracted["dish_name"]
    quantity = extracted["required_quantity"]

    if dish_name is None:
        message = "I am a restaurant ordering assistant. Please place an order with a dish name and quantity."
        return {
            "dish_name": "",
            "required_quantity": 0,
            "available_quantity": "0",
            "status": "unrelated",
            "messages": [message],
            "final_result": "not_completed",
        }

    return {
        "dish_name": dish_name,
        "required_quantity": quantity,
        "available_quantity": "0",
        "status": "extracting",
        "messages": [f"You requested {quantity} {dish_name}(s)."],
    }


def order_confirm(state: RestaurantState) -> dict:
    if state["status"] == "unrelated":
        return {"status": "unavailable", "final_result": "not_completed"}

    dish_name = state["dish_name"]
    required_quantity = state["required_quantity"]
    menu_match = next(
        (m for m in MENU if dish_name.lower() in {m.lower(), m.lower() + "s", m.lower() + "es"}),
        None,
    )

    if menu_match is None:
        return {
            "dish_name": dish_name,
            "available_quantity": "0",
            "status": "not_available",
            "messages": [f"{dish_name} is not on the menu."],
        }

    available_quantity = MENU[menu_match]
    if available_quantity == 0 or required_quantity <= 0:
        return {
            "dish_name": menu_match,
            "available_quantity": "0",
            "status": "not_available",
            "messages": [f"{menu_match} is not available."],
        }

    if required_quantity <= available_quantity:
        MENU[menu_match] -= required_quantity
        return {
            "reserved": required_quantity,
            "dish_name": menu_match,
            "required_quantity": required_quantity,
            "available_quantity": str(available_quantity),
            "status": "confirmed",
            "messages": [f"{menu_match} is available for your full order of {required_quantity}."],
        }

    return {
        "dish_name": menu_match,
        "available_quantity": str(available_quantity),
        "status": "partial",
        "messages": [
            f"We have only {available_quantity} {menu_match}(s), not the requested {required_quantity}."
        ],
    }


def order_resolution(state: RestaurantState) -> dict:
    # interrupt() pauses the graph until the web page or terminal sends an answer.
    # This node re-runs on resume, so nothing above this line may change anything.
    answer = interrupt({"status": state["status"], "question": state["messages"][-1]})
    action = answer.get("action")
    dish_name = state["dish_name"]

    if action == "accept" and state["status"] == "partial":
        quantity = min(int(state["available_quantity"]), MENU[dish_name])
        if quantity > 0:
            MENU[dish_name] -= quantity
            return {
                "required_quantity": quantity,
                "reserved": quantity,
                "status": "confirmed",
                "messages": [f"Proceeding with {quantity} x {dish_name}."],
            }

    remaining = state["order_retry_attempts"] - 1
    if action == "new" and remaining > 0:
        return {
            "order_retry_attempts": remaining,
            "user_input": answer.get("text", ""),
            "status": "new_order",
            "messages": [f"New order: {answer.get('text', '')} ({remaining} order attempt(s) left)"],
        }

    return {
        "order_retry_attempts": max(remaining, 0),
        "status": "failed",
        "messages": ["Sorry, we could not complete your order. No order was placed."],
    }


def route_after_extract(state: RestaurantState) -> Literal["confirm", "end"]:
    if state["status"] in {"unrelated", "failed"}:
        return "end"
    return "confirm"


def route_after_confirm(state: RestaurantState) -> Literal["cook", "resolve", "end"]:
    if state["status"] == "confirmed":
        return "cook"
    if state["status"] in {"partial", "not_available"}:
        return "resolve"
    return "end"


def cook(
    state: RestaurantState,
) -> dict:
    if COOK_RANDOM() < COOK_SUCCESS_PROBABILITY:
        return {
            "status": "ready",
            "messages": [f"The {state['dish_name']} is cooked and ready."],
        }

    remaining_attempts = max(state["cook_retry_attempts"] - 1, 0)
    return {
        "cook_retry_attempts": remaining_attempts,
        "status": "cook_failed",
        "messages": [f"Cooking failed. {remaining_attempts} cook retry/retries remain."],
    }


def route_after_cook(state: RestaurantState) -> Literal["serve", "cook", "end"]:
    if state["status"] == "ready":
        return "serve"
    if state["cook_retry_attempts"] > 0:
        return "cook"
    return "end"


def serve(state: RestaurantState) -> dict:
    if SERVE_RANDOM() < SERVE_SUCCESS_PROBABILITY:
        return {"status": "complete", "messages": ["Your order is served. Thank you!"]}

    serve_left = state["serve_retry_attempts"] - 1
    cook_left = state["cook_retry_attempts"]
    message = f"Serving failed. {serve_left} serve retry/retries remain."
    if serve_left > 0 and cook_left > 0:
        # Cooking the dish again uses up one cook retry.
        return {
            "serve_retry_attempts": serve_left,
            "cook_retry_attempts": cook_left - 1,
            "status": "recook",
            "messages": [message, "Cooking a fresh plate."],
        }
    return {"serve_retry_attempts": serve_left, "status": "serve_failed", "messages": [message]}


def route_after_serve(state: RestaurantState) -> Literal["cook", "end"]:
    return "cook" if state["status"] == "recook" else "end"


def final_result(state: RestaurantState) -> dict:
    if state["status"] == "complete":
        return {"final_result": "completed", "messages": ["Final result: order completed."]}
    if state.get("reserved"):
        MENU[state["dish_name"]] += state["reserved"]  # return unserved stock
    return {
        "reserved": 0,
        "final_result": "not_completed",
        "messages": ["Sorry, we could not complete your order. Final result: not completed."],
    }


def build_graph():
    builder = StateGraph(RestaurantState)
    builder.add_node("extract_order", extract_order)
    builder.add_node("order_confirm", order_confirm)
    builder.add_node("order_resolution", order_resolution)
    builder.add_node("cook", cook)
    builder.add_node("serve", serve)
    builder.add_node("final_result", final_result)

    builder.set_entry_point("extract_order")
    builder.add_conditional_edges(
        "extract_order",
        route_after_extract,
        {"confirm": "order_confirm", "end": "final_result"},
    )
    builder.add_conditional_edges(
        "order_confirm",
        route_after_confirm,
        {"cook": "cook", "resolve": "order_resolution", "end": "final_result"},
    )
    builder.add_conditional_edges(
        "order_resolution",
        lambda state: (
            "extract" if state["status"] == "new_order"
            else "cook" if state["status"] == "confirmed"
            else "end"
        ),
        {"extract": "extract_order", "cook": "cook", "end": "final_result"},
    )
    builder.add_conditional_edges(
        "cook",
        route_after_cook,
        {"serve": "serve", "cook": "cook", "end": "final_result"},
    )
    builder.add_conditional_edges(
        "serve",
        route_after_serve,
        {"cook": "cook", "end": "final_result"},
    )
    builder.add_edge("final_result", END)
    return builder.compile(checkpointer=MemorySaver())


restaurant_graph = build_graph()


def start_order(user_input: str, thread_id: str) -> dict:
    initial_state: RestaurantState = {
        "messages": [],
        "user_input": user_input,
        "dish_name": "",
        "required_quantity": 0,
        "available_quantity": "0",
        "status": "extracting",
        "order_retry_attempts": 3,
        "cook_retry_attempts": 2,
        "serve_retry_attempts": 2,
        "user_choice": "",
        "final_result": "",
        "reserved": 0,
    }
    return _run(initial_state, thread_id)


def resume_order(thread_id: str, action: str, text: str = "") -> dict:
    return _run(Command(resume={"action": action, "text": text}), thread_id)


def is_waiting(thread_id: str) -> bool:
    return bool(restaurant_graph.get_state({"configurable": {"thread_id": thread_id}}).next)


def _run(graph_input, thread_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    restaurant_graph.invoke(graph_input, config)
    snapshot = restaurant_graph.get_state(config)
    return {**snapshot.values, "waiting": bool(snapshot.next)}


def main():
    print("Restaurant AI Agent")
    print("Menu:", ", ".join(f"{dish}: {qty}" for dish, qty in MENU.items()))
    thread_id = str(uuid.uuid4())
    result = start_order(input("Enter your order: "), thread_id)
    while result["waiting"]:
        print(result["messages"][-1])
        action = input("Type 'accept', 'new' or 'cancel': ").strip().lower()
        text = input("New order: ") if action == "new" else ""
        result = resume_order(thread_id, action, text)
    print("\n".join(result["messages"]))


if __name__ == "__main__":
    main()
