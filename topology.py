from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel
from mininet.link import TCLink

def smart_city_v2():
    net = Mininet(
        controller=RemoteController,
        switch=OVSSwitch,
        link=TCLink
    )

    print("*** Kontrolcü Ekleniyor (Ryu) ***")
    net.addController('c0', controller=RemoteController, ip='127.0.0.1', port=6633)
    
    # 1. Core Layer
    core = net.addSwitch('s1')

    # 2. Zone Switches (Aggregation Layer)
    zones = {
        'Traffic':  {'sw': net.addSwitch('s2'), 'bw': 15, 'delay': '5ms',  'hosts': 15},
        'Safety':   {'sw': net.addSwitch('s3'), 'bw': 30, 'delay': '2ms',  'hosts': 10},
        'Utility':  {'sw': net.addSwitch('s4'), 'bw': 5,  'delay': '12ms', 'hosts': 20},
        'Health':   {'sw': net.addSwitch('s5'), 'bw': 100, 'delay': '1ms', 'hosts': 10}
    }

    # Connect Zones to Core
    for zone_name, data in zones.items():
        net.addLink(core, data['sw'], bw=100) # Omurga bağlantısı geniş bant

    # 3. Host Generation (Dinamik)
    host_count = 0
    for zone_name, data in zones.items():
        print(f"*** {zone_name} Bölgesi Oluşturuluyor: {data['hosts']} cihaz ekleniyor...")
        for i in range(data['hosts']):
            # Benzersiz IP ve isim
            h_name = f'h{host_count}'
            ip_addr = f'10.0.{list(zones.keys()).index(zone_name)+1}.{i+1}/24'
            
            host = net.addHost(h_name, ip=ip_addr)
            # Bölgeye özel bant genişliği ve gecikme parametreleri
            net.addLink(host, data['sw'], bw=data['bw'], delay=data['delay'])
            host_count += 1

    print(f"*** Toplam {host_count} Host ile Şehir Ağı Başlatılıyor... ***")
    net.start()
    CLI(net)
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    smart_city_v2()