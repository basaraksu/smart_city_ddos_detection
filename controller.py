from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.ofproto import ofproto_v1_3
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.lib.packet import packet, ethernet, ipv4, tcp, udp
from ryu.lib import hub
from flow_tracker import FlowTracker
import warnings
import time
warnings.filterwarnings('ignore')

class SmartCityController(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    
    def __init__(self, *_args, **_kwargs):
        super(SmartCityController, self).__init__(*_args, **_kwargs)
        self.mac_to_port = {}
        self.datapaths = {}
        self.tracker = FlowTracker()
        self.monitor_thread = hub.spawn(self._monitor)
        self.logger.info("Smart City Controller is starting...")
    ...
    
    
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_connected(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        self.logger.info(f"Switch connected with datapath ID: {datapath.id}") 
        
         # Default rule: send unknown packets to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER)]
        self.add_flow(datapath, 0, match, actions)
        self.logger.info(f"Default rule installed on switch {datapath.id}")
    ...     
    
    
    @set_ev_cls(ofp_event.EventOFPStateChange,[MAIN_DISPATCHER, DEAD_DISPATCHER])
    def state_change_handler(self, ev):
        datapath = ev.datapath
        if ev.state == MAIN_DISPATCHER:
            self.datapaths[datapath.id] = datapath
            self.logger.info("Switch %s registered", datapath.id)
        elif ev.state == DEAD_DISPATCHER:
            if datapath.id in self.datapaths:
                del self.datapaths[datapath.id]
                self.logger.info("Switch %s removed", datapath.id)
    ...



    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        body = ev.msg.body
        datapath = ev.msg.datapath
        
        for stat in body:
            if stat.priority == 0:
                continue

            duration = max(stat.duration_sec, 0.000001)
            packets = stat.packet_count
            bytes_count = stat.byte_count

            if packets == 0:
                continue


            # Skip flows with too few packets (not enough data yet)
            if packets < 5:
                continue

            # Build features from OVS stats
            features = {
                'Bwd Pkts/s':     0,  # we'll approximate below
                'Bwd Header Len': 0,
                'Flow IAT Max':   0,
                'Flow IAT Mean':  duration / max(packets, 1) * 1e6,
                'Tot Fwd Pkts':   packets,
                'Bwd IAT Tot':    0,
                'Flow Pkts/s':    packets / duration,
                'Fwd Header Len': bytes_count / max(packets, 1),
                'Flow Duration':  duration * 1e6,
                'Fwd IAT Min':    0,
            }

            import numpy as np
            feature_order = [
                'Bwd Pkts/s', 'Bwd Header Len', 'Flow IAT Max',
                'Flow IAT Mean', 'Tot Fwd Pkts', 'Bwd IAT Tot',
                'Flow Pkts/s', 'Fwd Header Len', 'Flow Duration',
                'Fwd IAT Min'
            ]

            vector = np.array([[features[f] for f in feature_order]])
            prediction = self.tracker.model.predict(vector)[0]

            if prediction == 1:
                self.logger.warning(
                    "[DDoS DETECTED] switch=%s packets=%s pkts/s=%.2f",
                    datapath.id, packets, packets/duration)
            else:
                self.logger.info(
                    "[Normal] switch=%s packets=%s pkts/s=%.2f",
                    datapath.id, packets, packets/duration)
    ...            
                   
    
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)
        src = eth.src
        dst = eth.dst
        dpid = datapath.id

        # Ignore IPv6 multicast noise
        if dst.startswith('33:33'):
            return

        # MAC learning and forwarding
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port
        self.logger.info(f"Learned: switch={dpid} mac={src} port={in_port}")

        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
            self.logger.info(f"Known dst={dst} sending to port={out_port}")
        else:
            out_port = ofproto.OFPP_FLOOD
            self.logger.info(f"Unknown dst={dst} flooding!")

        actions = [parser.OFPActionOutput(out_port)]
        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst)
            self.add_flow(datapath, 1, match, actions)

        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=msg.data)
        datapath.send_msg(out)
    ...
    
        
    def add_flow(self, datapath, priority, match, actions):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=priority, match=match, instructions=inst)   
        datapath.send_msg(mod)
    ...       
    
    
    def _monitor(self):
        while True:
            self._request_flow_stats()
            self.tracker.cleanup_old_flows()
            hub.sleep(5)
    ...        
    

    def _request_flow_stats(self):
        # We need to track connected switches
        for dp in self.datapaths.values():
            self._send_flow_stats_request(dp)
    ...


    def _send_flow_stats_request(self, datapath):
        parser = datapath.ofproto_parser
        req = parser.OFPFlowStatsRequest(datapath)
        datapath.send_msg(req)
        self.logger.info("[Monitor] Requesting stats from switch %s", datapath.id)
    ...
...

    
    
    
    