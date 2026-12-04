/* Run from Packet Tracer's file script debugger in an empty Logical workspace. */
function buildCampusLinkBaseline(configureOnly) {
    var network = ipc.network();
    var workspace = ipc.appWindow().getActiveWorkspace().getLogicalWorkspace();
    if (!configureOnly && network.getDeviceCount() !== 0) {
        throw new Error("Open a blank Packet Tracer file before running the baseline builder.");
    }

    var sites = [
        { name: "A", x: 250, y: 180, hostY: 35, gateway: "10.20.0.1", pc: "10.20.0.2" },
        { name: "B", x: 530, y: 180, hostY: 35, gateway: "10.20.0.65", pc: "10.20.0.66" },
        { name: "C", x: 810, y: 180, hostY: 35, gateway: "10.20.0.129", pc: "10.20.0.130" },
        { name: "D", x: 810, y: 370, hostY: 525, gateway: "10.20.0.193", pc: "10.20.0.194" },
        { name: "E", x: 530, y: 370, hostY: 525, gateway: "10.20.1.1", pc: "10.20.1.2" },
        { name: "F", x: 250, y: 370, hostY: 525, gateway: "10.20.1.65", pc: "10.20.1.66" }
    ];
    var circuits = [
        ["A", "B", 2, 1, 2, 10], ["B", "C", 3, 5, 6, 10],
        ["C", "D", 4, 9, 10, 10], ["D", "E", 5, 13, 14, 10],
        ["E", "F", 6, 17, 18, 10], ["A", "F", 7, 21, 22, 10],
        ["E", "F", 8, 25, 26, 25], ["A", "F", 9, 29, 30, 25]
    ];
    var lanMask = "255.255.255.192";
    var wanMask = "255.255.255.252";
    var straight = 8100;
    var cross = 8101;

    function addDevice(type, model, name, x, y) {
        var originalName = workspace.addDevice(type, model, x, y);
        if (!originalName) throw new Error("Could not add " + model + " for " + name);
        var device = network.getDevice(originalName);
        device.setName(name);
        return device;
    }

    function cable(a, portA, b, portB, type) {
        if (!workspace.createLink(a, portA, b, portB, type)) {
            throw new Error("Could not cable " + a + " " + portA + " to " + b + " " + portB);
        }
    }

    function port(number) {
        return "FastEthernet0/" + number;
    }

    function command(device, line, mode) {
        var result = device.enterCommand(line, mode || "");
        var status = result && (typeof result.first === "number" ? result.first : result[0]);
        if (typeof status === "number" && status !== 0) {
            throw new Error(device.getName() + " rejected " + line + " (status " + status + ")");
        }
    }

    function configurePort(device, number, address, mask, cost) {
        command(device, "interface " + port(number));
        command(device, "no switchport");
        command(device, "ip address " + address + " " + mask);
        if (cost) command(device, "ip ospf cost " + cost);
        command(device, "no shutdown");
        command(device, "exit");
    }

    sites.forEach(function (site, index) {
        site.distribution = "Campus-R0" + (index + 1);
        site.access = "Access-" + site.name;
        site.host = "PC-" + site.name;
        if (configureOnly) {
            site.device = network.getDevice(site.distribution);
            return;
        }
        site.device = addDevice(16, "3560-24PS", site.distribution, site.x, site.y);
        addDevice(1, "2960-24TT", site.access, site.x, (site.y + site.hostY) / 2);
        var host = addDevice(8, "PC-PT", site.host, site.x, site.hostY);
        host.setDhcpFlag(false);
        host.getPort("FastEthernet0").setIpSubnetMask(site.pc, lanMask);
        host.setDefaultGateway(site.gateway);
        cable(site.host, "FastEthernet0", site.access, port(1), straight);
        cable(site.access, port(2), site.distribution, port(1), straight);
    });

    if (!configureOnly) {
        circuits.forEach(function (circuit) {
            var a = sites[circuit[0].charCodeAt(0) - 65];
            var b = sites[circuit[1].charCodeAt(0) - 65];
            var interfaceName = port(circuit[2]);
            cable(a.distribution, interfaceName, b.distribution, interfaceName, cross);
        });
    }

    sites.forEach(function (site) {
        var device = site.device;
        if (device.isBooting()) device.skipBoot();
        command(device, "hostname " + site.distribution, "global");
        command(device, "ip routing");
        configurePort(device, 1, site.gateway, lanMask, 0);
        var addresses = [site.gateway];
        circuits.forEach(function (circuit) {
            var index = circuit[0] === site.name ? 3 : circuit[1] === site.name ? 4 : 0;
            if (index) {
                var address = "10.10.0." + circuit[index];
                configurePort(device, circuit[2], address, wanMask, circuit[5]);
                addresses.push(address);
            }
        });
        command(device, "router ospf 1");
        command(device, "router-id " + site.gateway);
        command(device, "passive-interface " + port(1));
        addresses.forEach(function (address) {
            command(device, "network " + address + " 0.0.0.0 area 0");
        });
        command(device, "end");
        command(device, "write memory", "enable");
    });

    dprint("CampusLink baseline built. Check the OSPF neighbors and ping PC-F from PC-A.");
}
