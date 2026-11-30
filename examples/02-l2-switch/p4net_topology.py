"""第 14 章的 P4Net 双主机静态单播实验。"""

from pathlib import Path

from p4net import Network
from p4net.topo import Topology


topology = Topology()
h1 = topology.add_host("h1", ip="10.14.0.1/24", mac="02:00:00:00:00:01")
h2 = topology.add_host("h2", ip="10.14.0.2/24", mac="02:00:00:00:00:02")
s1 = topology.add_switch(
    "s1", p4_src=Path(__file__).with_name("l2_switch.p4"), device_id=14, log_level="debug"
)
topology.add_link(h1, s1, port_b=1)
topology.add_link(h2, s1, port_b=2)


def setup(net: Network) -> None:
    """设置静态邻居并通过 P4Runtime 配置单播表项。"""
    for source, destination in ((h1, h2), (h2, h1)):
        net.host(source.name).exec([
            "ip", "neigh", "replace", str(destination.ip).split("/")[0],
            "lladdr", destination.mac, "nud", "permanent", "dev", f"{source.name}-eth0",
        ])

    client = net.switch(s1.name).client
    for host, port in ((h1, 1), (h2, 2)):
        client.insert_table_entry(
            table="MyIngress.dmac",
            match={"hdr.ethernet.dst": host.mac},
            action="MyIngress.forward",
            params={"port": port},
        )
