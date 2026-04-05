import time
import pickle
import numpy as np


class FlowTracker:
    def __init__(self):
        self.flows = {}
        self.model = pickle.load(open("insdn_xgb_top10.pkl", "rb"))
        print("[FlowTracker] Initialized with model:", "insdn_xgb_top10.pkl")

    def get_flow_key(self, src_ip, dst_ip, src_port, dst_port, proto):
        return (src_ip, dst_ip, src_port, dst_port, proto)

    def update_flow(self, flow_key, packet_size, header_len, direction, timestamp):
        if flow_key not in self.flows:
            self.flows[flow_key] = {
                "start_time": timestamp,
                "fwd_pkts": 0,
                "bwd_pkts": 0,
                "fwd_header_len": 0,
                "bwd_header_len": 0,
                "fwd_iat_min": 0,
                "bwd_iat_tot": 0,
                "all_iat_sum": 0,
                "all_iat_count": 0,
                "all_iat_max": 0,
                "all_iat_min": 0,
                "last_fwd_time": None,
                "last_bwd_time": None,
                "last_time": None,
            }

        flow = self.flows[flow_key]
        now = timestamp

        # Update inter-arrival times
        if flow["last_time"] is not None:
            iat = now - flow["last_time"]
            flow["all_iat_sum"] += iat
            flow["all_iat_count"] += 1
            flow["all_iat_max"] = max(flow["all_iat_max"], iat)
            flow["all_iat_min"] = (
                min(flow["all_iat_min"], iat) if flow["all_iat_min"] != 0 else iat
            )
        flow["last_time"] = now

        if direction == "fwd":
            if flow["last_fwd_time"] is not None:
                fwd_iat = now - flow["last_fwd_time"]
                flow["fwd_iat_min"] = (
                    min(flow["fwd_iat_min"], fwd_iat)
                    if flow["fwd_iat_min"] != 0
                    else fwd_iat
                )
            flow["last_fwd_time"] = now
            flow["fwd_pkts"] += 1
            flow["fwd_header_len"] += header_len
        else:
            if flow["last_bwd_time"] is not None:
                bwd_iat = now - flow["last_bwd_time"]
                flow["bwd_iat_tot"] += bwd_iat
            flow["last_bwd_time"] = now
            flow["bwd_pkts"] += 1
            flow["bwd_header_len"] += header_len

    def get_features(self, flow_key):
        flow = self.flows.get(flow_key)
        if not flow:
            return None

        now = time.time()
        duration = max(now - flow["start_time"], 0.000001)
        total_pkts = flow["fwd_pkts"] + flow["bwd_pkts"]

        features = {
            "Bwd Pkts/s": flow["bwd_pkts"] / duration,
            "Bwd Header Len": flow["bwd_header_len"],
            "Flow IAT Max": flow["all_iat_max"],
            "Flow IAT Mean": (
                flow["all_iat_sum"] / flow["all_iat_count"]
                if flow["all_iat_count"] > 0
                else 0
            ),
            "Tot Fwd Pkts": flow["fwd_pkts"],
            "Bwd IAT Tot": flow["bwd_iat_tot"],
            "Flow Pkts/s": total_pkts / duration,
            "Fwd Header Len": flow["fwd_header_len"],
            "Flow Duration": duration * 1e6,  # convert to microseconds
            "Fwd IAT Min": flow["fwd_iat_min"],
        }
        return features

    def predict(self, flow_key):
        features = self.get_features(flow_key)
        if features is None:
            return None

        # Build feature vector in exact training order
        feature_order = [
            "Bwd Pkts/s",
            "Bwd Header Len",
            "Flow IAT Max",
            "Flow IAT Mean",
            "Tot Fwd Pkts",
            "Bwd IAT Tot",
            "Flow Pkts/s",
            "Fwd Header Len",
            "Flow Duration",
            "Fwd IAT Min",
        ]

        vector = np.array([[features[f] for f in feature_order]])
        prediction = self.model.predict(vector)[0]
        return int(prediction)
    
    
    def cleanup_old_flows(self, max_age=60):
        now = time.time()
        expired = [
            key for key, flow in self.flows.items()
            if now - flow['last_time'] > max_age
        ]
        for key in expired:
            del self.flows[key]
        if expired:
            print(f"[FlowTracker] Cleaned up {len(expired)} expired flows")
