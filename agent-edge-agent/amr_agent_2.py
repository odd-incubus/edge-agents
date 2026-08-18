import json
import requests
import paho.mqtt.client as mqtt

# --- Agent State (Node 2 in GUI) ---
AGENT_ID = "AMR-02"
STATE = {
    "battery_level": 85,
    "current_location": "Aisle_2",
    "current_load": 0,
    "max_capacity": 1000
}

# Local AI settings (Node 3 in GUI)
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "phi3"

def ask_llm(task_json):
    """Passes the task and the agent's state to the local AI to get a bid."""
    
    prompt = f"""
    You are the edge intelligence for {AGENT_ID}, an Autonomous Mobile Robot in a KION warehouse. 
    Your current state: Battery: {STATE['battery_level']}%, Location: {STATE['current_location']}, Load: {STATE['current_load']}kg, Max Capacity: {STATE['max_capacity']}kg.
    
    Task Announcement: {json.dumps(task_json)}
    
    Rules:
    1. If battery is < 20% or task weight > max capacity, refuse (`will_accept`: false).
    2. If you accept, calculate a `bid_price` (1-100). Lower is better. If the task origin is {STATE['current_location']}, bid very low (10-20). If far away, bid higher.
    3. Reply ONLY with a valid JSON object.
    
    Format: {{"will_accept": true/false, "bid_price": int, "estimated_time_sec": int, "reasoning": "string"}}
    """

    payload = {
        "model": MODEL,
        "format": "json",  # Forces strict JSON output
        "stream": False,
        "messages": [
            {"role": "system", "content": "You are a warehouse machine that only outputs strict JSON."},
            {"role": "user", "content": prompt}
        ]
    }

    print(f"[{AGENT_ID}] Thinking...")
    response = requests.post(OLLAMA_URL, json=payload)
    
    try:
        return response.json()["message"]["content"]
    except Exception as e:
        return json.dumps({"error": "Failed to parse LLM response"})

# --- MQTT Callbacks (Nodes 1 & 4 in GUI) ---
def on_connect(client, userdata, flags, rc):
    print(f"[{AGENT_ID}] Connected to Warehouse Network (MQTT). Listening for tasks...")
    client.subscribe("warehouse/auction/task")

def on_message(client, userdata, msg):
    print(f"\n[{AGENT_ID}] Task received: {msg.payload.decode()}")
    
    try:
        task_data = json.loads(msg.payload.decode())
    except ValueError:
        print(f"[{AGENT_ID}] Invalid JSON received.")
        return

    # 1. Ask the AI Brain for a bid decision
    bid_response = ask_llm(task_data)
    
    # 2. Publish the bid back to the orchestrator
    bid_topic = f"warehouse/bids/{AGENT_ID}"
    client.publish(bid_topic, bid_response)
    print(f"[{AGENT_ID}] Published Bid to {bid_topic}:\n{bid_response}")

# --- Start the Agent ---
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

# Connect to the local Mosquitto broker we spun up in Docker
client.connect("localhost", 1883, 60)

# Keep the script running, listening for messages
client.loop_forever()