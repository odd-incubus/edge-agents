import json
import time
import paho.mqtt.client as mqtt

# --- Legacy Agent State ---
AGENT_ID = "AMR-03-Legacy"
STATE = {
    "battery_level": 90,
    "current_location": "Aisle_4", # Put it right next to the task
    "current_load": 0,
    "max_capacity": 1000
}

def evaluate_task_with_rules(task_json):
    """Evaluates the task using hardcoded if/else logic instead of an LLM."""
    print(f"[{AGENT_ID}] Evaluating task via hardcoded rules...")
    
    # Rule 1: Battery check
    if STATE["battery_level"] < 20:
        return {
            "will_accept": False, 
            "bid_price": None, 
            "reasoning": "[Legacy Logic] ERR_BATTERY_LOW"
        }
        
    # Rule 2: Capacity check
    if task_json.get("weight_kg", 0) > STATE["max_capacity"]:
        return {
            "will_accept": False, 
            "bid_price": None, 
            "reasoning": "[Legacy Logic] ERR_CAPACITY_EXCEEDED"
        }

    # Rule 3: Bid calculation based on exact string match
    if task_json.get("origin") == STATE["current_location"]:
        bid_price = 10
        reasoning = "[Legacy Logic] Location match. Applying base bid."
    else:
        bid_price = 60
        reasoning = "[Legacy Logic] Location mismatch. Applying distance penalty."
        
    return {
        "will_accept": True,
        "bid_price": bid_price,
        "estimated_time_sec": 45,
        "reasoning": reasoning
    }

# --- MQTT Callbacks ---
def on_connect(client, userdata, flags, rc, properties=None):
    print(f"[{AGENT_ID}] Connected to Warehouse Network (Legacy Mode).")
    client.subscribe("warehouse/auction/task")

def on_message(client, userdata, msg):
    try:
        task_data = json.loads(msg.payload.decode())
    except ValueError:
        return

    # 1. Run hardcoded logic
    # Adding a tiny sleep to simulate processing, though rules are instant
    time.sleep(0.1) 
    bid_response = evaluate_task_with_rules(task_data)
    
    # 2. Publish the bid
    bid_topic = f"warehouse/bids/{AGENT_ID}"
    client.publish(bid_topic, json.dumps(bid_response))
    print(f"[{AGENT_ID}] Published Bid: {bid_response['bid_price']} points.")

# --- Start the Agent (Using the updated v2 API) ---
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message

client.connect("localhost", 1883, 60)
client.loop_forever()