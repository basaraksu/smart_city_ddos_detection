import time
from flow_tracker import FlowTracker

tracker = FlowTracker()

# Simulate 5 packets from h1 to h2 (forward)
flow_key = ('10.0.1.1', '10.0.2.1', 5000, 80, 'TCP')

print("--- Simulating 5 forward packets ---")
for i in range(5):
    tracker.update_flow(flow_key, 
                        packet_size=64, 
                        header_len=20, 
                        direction='fwd', 
                        timestamp=time.time())
    time.sleep(0.1)

# Simulate 3 reply packets from h2 to h1 (backward)
print("--- Simulating 3 backward packets ---")
for i in range(3):
    tracker.update_flow(flow_key,
                        packet_size=64,
                        header_len=20,
                        direction='bwd',
                        timestamp=time.time())
    time.sleep(0.1)

# Get features
features = tracker.get_features(flow_key)
print("\n--- Extracted Features ---")
for k, v in features.items():
    print(f"{k}: {v:.4f}")
    

# Test prediction
print("\n--- Prediction ---")
result = tracker.predict(flow_key)
print(f"Prediction: {result} ({'DDoS DETECTED!' if result == 1 else 'Normal traffic'})")