# HTTP-based signaling server for WebRTC
from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import time
from threading import Lock

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# In-memory storage for clients and signaling messages
clients = {}  # client_id -> {"registered_at": timestamp, "status": "available/busy"}
pending_messages = {}  # client_id -> [list of messages]
clients_lock = Lock()

# Message timeout (messages older than this are removed)
MESSAGE_TIMEOUT = 300  # 5 minutes

def cleanup_old_messages():
    """Remove old messages and inactive clients"""
    current_time = time.time()
    with clients_lock:
        # Remove old messages
        for client_id in list(pending_messages.keys()):
            pending_messages[client_id] = [
                msg for msg in pending_messages[client_id] 
                if current_time - msg.get('timestamp', 0) < MESSAGE_TIMEOUT
            ]
            if not pending_messages[client_id]:
                del pending_messages[client_id]
        
        # Remove inactive clients (no activity for 10 minutes)
        for client_id in list(clients.keys()):
            if current_time - clients[client_id]['registered_at'] > 600:
                del clients[client_id]
                if client_id in pending_messages:
                    del pending_messages[client_id]

@app.route('/register', methods=['POST'])
def register_client():
    """Register a client with the signaling server"""
    data = request.get_json()
    client_id = data.get('client_id')
    
    if not client_id:
        return jsonify({"error": "client_id is required"}), 400
    
    with clients_lock:
        clients[client_id] = {
            "registered_at": time.time(),
            "status": "available"
        }
        if client_id not in pending_messages:
            pending_messages[client_id] = []
    
    cleanup_old_messages()
    return jsonify({"status": "registered", "client_id": client_id})

@app.route('/clients', methods=['GET'])
def list_clients():
    """Get list of available clients"""
    cleanup_old_messages()
    with clients_lock:
        available_clients = [
            client_id for client_id, info in clients.items() 
            if info['status'] == 'available'
        ]
    return jsonify({"clients": available_clients})

@app.route('/call', methods=['POST'])
def initiate_call():
    """Initiate a call to another client"""
    data = request.get_json()
    caller_id = data.get('caller_id')
    callee_id = data.get('callee_id')
    offer = data.get('offer')
    
    if not all([caller_id, callee_id, offer]):
        return jsonify({"error": "caller_id, callee_id, and offer are required"}), 400
    
    with clients_lock:
        if callee_id not in clients:
            return jsonify({"error": "Callee not found"}), 404
        
        if clients[callee_id]['status'] == 'busy':
            return jsonify({"error": "Callee is busy"}), 409
        
        # Mark both clients as busy
        clients[caller_id]['status'] = 'busy'
        clients[callee_id]['status'] = 'busy'
        
        # Send offer to callee
        message = {
            "type": "incoming_call",
            "caller_id": caller_id,
            "offer": offer,
            "timestamp": time.time()
        }
        if callee_id not in pending_messages:
            pending_messages[callee_id] = []
        pending_messages[callee_id].append(message)
    
    return jsonify({"status": "call_initiated"})

@app.route('/answer', methods=['POST'])
def answer_call():
    """Answer a call with SDP answer"""
    data = request.get_json()
    callee_id = data.get('callee_id')
    caller_id = data.get('caller_id')
    answer = data.get('answer')
    
    if not all([callee_id, caller_id, answer]):
        return jsonify({"error": "callee_id, caller_id, and answer are required"}), 400
    
    with clients_lock:
        if caller_id not in clients:
            return jsonify({"error": "Caller not found"}), 404
        
        # Send answer to caller
        message = {
            "type": "call_answered",
            "callee_id": callee_id,
            "answer": answer,
            "timestamp": time.time()
        }
        if caller_id not in pending_messages:
            pending_messages[caller_id] = []
        pending_messages[caller_id].append(message)
    
    return jsonify({"status": "answer_sent"})

@app.route('/ice-candidate', methods=['POST'])
def exchange_ice_candidate():
    """Exchange ICE candidates between clients"""
    data = request.get_json()
    from_client = data.get('from_client')
    to_client = data.get('to_client')
    candidate = data.get('candidate')
    
    if not all([from_client, to_client, candidate]):
        return jsonify({"error": "from_client, to_client, and candidate are required"}), 400
    
    with clients_lock:
        if to_client not in clients:
            return jsonify({"error": "Target client not found"}), 404
        
        # Send ICE candidate to target client
        message = {
            "type": "ice_candidate",
            "from_client": from_client,
            "candidate": candidate,
            "timestamp": time.time()
        }
        if to_client not in pending_messages:
            pending_messages[to_client] = []
        pending_messages[to_client].append(message)
    
    return jsonify({"status": "candidate_sent"})

@app.route('/reject', methods=['POST'])
def reject_call():
    """Reject an incoming call"""
    data = request.get_json()
    callee_id = data.get('callee_id')
    caller_id = data.get('caller_id')
    
    if not all([callee_id, caller_id]):
        return jsonify({"error": "callee_id and caller_id are required"}), 400
    
    with clients_lock:
        # Mark both clients as available again
        if caller_id in clients:
            clients[caller_id]['status'] = 'available'
        if callee_id in clients:
            clients[callee_id]['status'] = 'available'
        
        # Notify caller of rejection
        message = {
            "type": "call_rejected",
            "callee_id": callee_id,
            "timestamp": time.time()
        }
        if caller_id not in pending_messages:
            pending_messages[caller_id] = []
        pending_messages[caller_id].append(message)
    
    return jsonify({"status": "call_rejected"})

@app.route('/hangup', methods=['POST'])
def hangup_call():
    """End an ongoing call"""
    data = request.get_json()
    client_id = data.get('client_id')
    other_client = data.get('other_client')
    
    if not all([client_id, other_client]):
        return jsonify({"error": "client_id and other_client are required"}), 400
    
    with clients_lock:
        # Mark both clients as available again
        if client_id in clients:
            clients[client_id]['status'] = 'available'
        if other_client in clients:
            clients[other_client]['status'] = 'available'
        
        # Notify other client of hangup
        message = {
            "type": "call_ended",
            "from_client": client_id,
            "timestamp": time.time()
        }
        if other_client not in pending_messages:
            pending_messages[other_client] = []
        pending_messages[other_client].append(message)
    
    return jsonify({"status": "call_ended"})

@app.route('/poll', methods=['GET'])
def poll_messages():
    """Poll for pending messages for a client"""
    client_id = request.args.get('client_id')
    
    if not client_id:
        return jsonify({"error": "client_id is required"}), 400
    
    cleanup_old_messages()
    
    with clients_lock:
        if client_id not in clients:
            return jsonify({"error": "Client not registered"}), 404
        
        # Update client's last activity
        clients[client_id]['registered_at'] = time.time()
        
        # Get and clear pending messages
        messages = pending_messages.get(client_id, [])
        pending_messages[client_id] = []
    
    return jsonify({"messages": messages})

if __name__ == "__main__":
    print("HTTP Signaling server starting on http://0.0.0.0:8765")
    app.run(host="0.0.0.0", port=8765, debug=True)
