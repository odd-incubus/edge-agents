import json
import time
import paho.mqtt.client as mqtt

ORCHESTRATOR_ID = "Central-Dispatcher"
current_bids = {}

# --- MQTT Callbacks ---
def on_connect(client, userdata, flags, rc):
    print(f"[{ORCHESTRATOR_ID}] Connected to Warehouse Network.")
    # Subscribe to ALL bids using the '+' wildcard
    client.subscribe("warehouse/bids/+")
    print(f"[{ORCHESTRATOR_ID}] Listening for bids on 'warehouse/bids/+'...\n")

def on_message(client, userdata, msg):
    # Extract the Agent ID from the topic (e.g., "warehouse/bids/AMR-01" -> "AMR-01")
    topic_parts = msg.topic.split("/")
    agent_id = topic_parts[-1]
    
    try:
        bid_data = json.loads(msg.payload.decode())
        current_bids[agent_id] = bid_data
        print(f"[{ORCHESTRATOR_ID}] Received bid from {agent_id}: {bid_data['bid_price']} points. (Accepting: {bid_data.get('will_accept')})")
    except Exception as e:
        print(f"[{ORCHESTRATOR_ID}] Failed to parse bid from {agent_id}.")

# --- Start the Network Client ---
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

# Connect and start listening in the background
client.connect("localhost", 1883, 60)
client.loop_start() 

# --- The Auction Process ---
def run_auction():
    global current_bids
    
    # 1. Define the task
    task = {
        "task_id": "TSK-8899",
        "task_type": "transport",
        "origin": "Aisle_4",
        "destination": "Packing_Station_B",
        "weight_kg": 400,
        "priority": "high"
    }
    
    print(f"[{ORCHESTRATOR_ID}] ANNOUNCING NEW TASK: {task['task_id']}")
    print(json.dumps(task, indent=2))
    
    # Clear previous bids and publish the task
    current_bids.clear()
    client.publish("warehouse/auction/task", json.dumps(task))
    
    # 2. Wait for agents to think and reply
    print(f"[{ORCHESTRATOR_ID}] Waiting 5 seconds for agents to bid...\n")
    time.sleep(35)
    
    # 3. Evaluate the bids
    print(f"\n[{ORCHESTRATOR_ID}] --- AUCTION CLOSED ---")
    if not current_bids:
        print(f"[{ORCHESTRATOR_ID}] No bids received! Task {task['task_id']} is unassigned.")
        return

    winning_agent = None
    lowest_price = float('inf')
    
    for agent, bid in current_bids.items():
        if bid.get("will_accept") == True:
            price = bid.get("bid_price", 999)
            if price < lowest_price:
                lowest_price = price
                winning_agent = agent
                
    # 4. Announce the winner
    if winning_agent:
        print(f"[{ORCHESTRATOR_ID}] 🏆 WINNER: {winning_agent} won the task for {lowest_price} points!")
        print(f"[{ORCHESTRATOR_ID}] Reasoning provided: {current_bids[winning_agent].get('reasoning')}")
        
        # Optionally, publish the award so the robot knows to start moving
        award_msg = {"task_id": task["task_id"], "awarded_to": winning_agent}
        client.publish("warehouse/auction/award", json.dumps(award_msg))
    else:
        print(f"[{ORCHESTRATOR_ID}] ❌ All agents refused the task (e.g., due to battery or capacity).")

# Run a single auction for the demo
if __name__ == "__main__":
    time.sleep(1) # Brief pause to ensure MQTT connects
    run_auction()
    
    # Keep script alive for a moment to ensure final messages are sent
    time.sleep(2)
    client.loop_stop()