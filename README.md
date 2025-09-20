# WebRTC Audio Calling with HTTP Signaling

A minimal WebRTC implementation for direct audio calls between clients using HTTP-based signaling (no WebSocket required).

## 🚀 Quick Start

### 1. Start the Signaling Server
```bash
cd signal-server
pip install -r requirements.txt
python3 app.py
```
Server runs on `http://localhost:8765`

### 2. Open Client
Open `client/client.html` in two browser tabs

### 3. Make a Call
1. **Tab 1**: Register as "client1"
2. **Tab 2**: Register as "client2" 
3. **Tab 1**: Select "client2" from dropdown and click "Call"
4. **Tab 2**: Accept the incoming call popup

## 📋 API Endpoints

### Registration & Discovery
- `POST /register` - Register client with server
- `GET /clients` - List available clients
- `GET /poll?client_id=X` - Poll for incoming messages

### Call Management  
- `POST /call` - Initiate call to another client
- `POST /answer` - Answer incoming call
- `POST /reject` - Reject incoming call
- `POST /hangup` - End ongoing call

### WebRTC Signaling
- `POST /ice-candidate` - Exchange ICE candidates

## 🔄 Request Flow

### Successful Call Flow

```
1. Registration Phase
   Client1 → POST /register {"client_id": "client1"}
   Client2 → POST /register {"client_id": "client2"}

2. Discovery Phase  
   Client1 → GET /clients
   Server → {"clients": ["client1", "client2"]}

3. Call Initiation
   Client1 → POST /call {"caller_id": "client1", "callee_id": "client2", "offer": {...}}
   Server → Stores incoming_call message for client2

4. Call Detection (Polling)
   Client2 → GET /poll?client_id=client2
   Server → {"messages": [{"type": "incoming_call", "caller_id": "client1", "offer": {...}}]}

5. Call Answer
   Client2 → POST /answer {"caller_id": "client1", "callee_id": "client2", "answer": {...}}
   Server → Stores call_answered message for client1

6. Answer Detection
   Client1 → GET /poll?client_id=client1  
   Server → {"messages": [{"type": "call_answered", "answer": {...}}]}

7. ICE Exchange (Multiple)
   Client1/2 → POST /ice-candidate {"from_client": "X", "to_client": "Y", "candidate": {...}}
   
8. WebRTC Connection Established
   [Direct P2P audio connection between clients]

9. Call End
   Client1 → POST /hangup {"client_id": "client1", "other_client": "client2"}
```

### Call Rejection Flow

```
1-4. [Same as above]

5. Call Rejection
   Client2 → POST /reject {"caller_id": "client1", "callee_id": "client2"}
   
6. Rejection Detection
   Client1 → GET /poll?client_id=client1
   Server → {"messages": [{"type": "call_rejected", "callee_id": "client2"}]}
```

## 🏗️ Architecture

```
┌─────────────┐    HTTP Requests    ┌─────────────┐
│   Client 1  │◄──────────────────►│   Server    │
│  (Browser)  │                    │   (Flask)   │
└─────────────┘                    └─────────────┘
       │                                  │
       │           Polling every 1s       │
       │◄─────────────────────────────────┘
       │
       │ WebRTC P2P Audio (after signaling)
       │◄─────────────────────────────────┐
       │                                  │
┌─────────────┐    HTTP Requests    ┌─────────────┐
│   Client 2  │◄──────────────────►│   Server    │
│  (Browser)  │                    │   (Flask)   │
└─────────────┘                    └─────────────┘
```

## 📡 Message Types

### Server → Client (via polling)
- `incoming_call` - Someone is calling you
- `call_answered` - Your call was accepted
- `call_rejected` - Your call was rejected
- `ice_candidate` - WebRTC connection data
- `call_ended` - Other party hung up

### Client Status
- `available` - Ready to receive calls
- `busy` - Currently in a call

## 🔧 Technical Details

### WebRTC Configuration
- **Audio only** (no video)
- **STUN servers** for NAT traversal
- **No TURN servers** (limited cross-network support)

### Polling System
- Clients poll every **1 second** for messages
- **1-second delay** for call notifications
- Messages auto-expire after **5 minutes**

### Limitations
- **Web browsers only** (no mobile apps)
- **Requires both clients online**
- **May fail on restrictive networks** (needs TURN for production)
- **No call history or persistence**

## 🚀 Production Considerations

For production deployment, consider:
- Add **TURN servers** for better connectivity
- Replace polling with **SSE** or **WebSocket**
- Add **Firebase FCM** for mobile push notifications
- Implement **authentication & authorization**
- Add **call logging & analytics**
- Use **HTTPS** and secure signaling

## 📁 Project Structure

```
webrtc/
├── client/
│   └── client.html          # WebRTC client interface
├── signal-server/
│   ├── app.py              # Flask signaling server
│   └── requirements.txt    # Python dependencies
└── README.md              # This file
```

## 🎯 Key Features

- ✅ **HTTP-based signaling** (no WebSocket complexity)
- ✅ **Direct client-to-client calling** (no rooms required)
- ✅ **Audio-only calls** (simplified WebRTC)
- ✅ **Call accept/reject** functionality
- ✅ **Real-time client discovery**
- ✅ **Proper call state management**
