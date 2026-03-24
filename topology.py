from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel
from mininet.link import TCLink

def smart_city():
    net = Mininet(
        controller=RemoteController,
        switch=OVSSwitch,
        link=TCLink
    )

    # Add remote Ryu controller
    net.addController('c0',
                      controller=RemoteController,
                      ip='127.0.0.1',
                      port=6633)
    
    # Core switch
    core = net.addSwitch('s1')

    # Zone switches
    traffic_sw  = net.addSwitch('s2')
    safety_sw   = net.addSwitch('s3')
    utility_sw  = net.addSwitch('s4')
    health_sw   = net.addSwitch('s5')

    # Connect zones to core
    net.addLink(core, traffic_sw)
    net.addLink(core, safety_sw)
    net.addLink(core, utility_sw)
    net.addLink(core, health_sw)
    
    # Traffic zone hosts
    h1 = net.addHost('h1', ip='10.1.0.1/24')  # Traffic camera
    h2 = net.addHost('h2', ip='10.1.0.2/24')  # Traffic light
    net.addLink(h1, traffic_sw, bw=10, delay='5ms')
    net.addLink(h2, traffic_sw, bw=10, delay='5ms')

    # Safety zone hosts
    h3 = net.addHost('h3', ip='10.2.0.1/24')  # Surveillance
    h4 = net.addHost('h4', ip='10.2.0.2/24')  # Emergency unit
    net.addLink(h3, safety_sw, bw=20, delay='2ms')
    net.addLink(h4, safety_sw, bw=20, delay='2ms')

    # Utility zone hosts
    h5 = net.addHost('h5', ip='10.3.0.1/24')  # Smart meter
    h6 = net.addHost('h6', ip='10.3.0.2/24')  # Water sensor
    net.addLink(h5, utility_sw, bw=5, delay='10ms')
    net.addLink(h6, utility_sw, bw=5, delay='10ms')

    # Healthcare zone hosts
    h7 = net.addHost('h7', ip='10.4.0.1/24')  # Hospital
    h8 = net.addHost('h8', ip='10.4.0.2/24')  # Ambulance
    net.addLink(h7, health_sw, bw=50, delay='1ms')
    net.addLink(h8, health_sw, bw=50, delay='1ms')

    print("*** Smart City Network ***")
    net.start()
    CLI(net)
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    smart_city()