# CampusLink Planner baseline in Cisco Packet Tracer

1. In Logical view add six 3560-24PS multilayer switches (Switches palette),
   six 2960 access switches and six PC-PT hosts. Label each group A through F.
2. For each group use copper straight-through from PC FastEthernet0 to the
   2960 Fa0/1, and from 2960 Fa0/2 to the 3560 Fa0/1.
3. Cable the eight WAN circuits between the 3560s using copper cross-over
   and the exact ports in [wiring.csv](../pkt/baseline/wiring.csv). Both ends use the port shown for the row.
4. In each 3560's CLI, decline the initial configuration dialog if prompted,
   press Enter, and paste the corresponding file in [raw/ios](../raw/ios). When the
   prompt returns, run copy running-config startup-config and accept the
   default destination filename. On each PC, enter the values from [pcs.csv](../pkt/baseline/pcs.csv)
   under Desktop > IP Configuration > Static.
5. Keep Packet Tracer in Realtime while OSPF converges. On the 3560s, use
   show ip interface brief and show ip ospf neighbor. On PC-A, open Desktop >
   Command Prompt and ping 10.20.1.66 (PC-F). Repeat the first ping if needed
   while ARP resolves. Check the remaining building pairs as well.
6. For L6, shut down Fa0/7 on the A 3560 and leave Fa0/9 up. After reconvergence,
   repeat the A-to-F ping. On A, show ip route should list the route to
   10.20.1.64/26 via 10.10.0.30 on Fa0/9. Restore Fa0/7 with no shutdown.
   For L5, shut down Fa0/6 on the E 3560 and leave Fa0/8 up. Repeat from PC-E
   to PC-F. On E, expect the spare next hop 10.10.0.26 on Fa0/8.
   Restore Fa0/6 after the test.
7. Save the working topology with File > Save As > CampusLink_Baseline.pkt.
   To see packets move, switch to Simulation, filter for ICMP, issue a ping
   and use Capture/Forward or Auto Capture/Play.

This is a logical routing and failover lab. Its WAN circuits use copper
FastEthernet as simulator substitutes. The CampusLink media plan separately
records the intended fibre types and 1 Gbps requirements.
