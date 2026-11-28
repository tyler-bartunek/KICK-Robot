
from connection import RobotAvailabilityMonitor, DNSWorker, RobotProfileManager, RobotProfile


class FakeAvailabilityMonitor(RobotAvailabilityMonitor):
    """
    A fake implementation of the RobotAvailabilityMonitor class for testing purposes.
    """
    def __init__(self, profile: RobotProfile):
        super().__init__(profile)
        
    
    def track_availability(self, fast_interval=0.5, slow_interval=7.0, warmup=2.0):
            was_available = False
            self.profile.bridge_available = True  # Assume available until proven otherwise
            
            while self.profile.bridge_available:  # tracking-lifetime condition still TBD, per earlier
                # Simulate availability changes for testing
                if not was_available:
                    was_available = True
                    self.profile.bridge_available = True
                    self.bridge_available.emit(self.profile.hostname, True)
                else:
                    was_available = False
                    self.profile.bridge_available = False
                    self.bridge_available.emit(self.profile.hostname, False)
                    
    #Stop method inherited from RobotAvailabilityMonitor, no need to override
    
class FakemDNSBrowser:
    """
    A fake implementation of the mDNS browser for testing purposes.
    """
    def __init__(self):
        self.services = {}
    
    def add_service(self, service_type, name, info):
        self.services[name] = info
    
    def remove_service(self, service_type, name):
        if name in self.services:
            del self.services[name]
            
class FakeServiceStateChange:
    """
    A fake implementation of the ServiceStateChange class for testing purposes.
    """
    Added = "added"
    Updated = "updated"
    
class FakeServiceInfo:
    """
    A fake implementation of the ServiceInfo class for testing purposes.
    """
    def __init__(self, server, port):
        self.server = server
        self.port = port
    
    def parsed_addresses(self):
        return ["127.0.0.1"]
    
        
class FakeDNSWorker(DNSWorker):
    
    """
    A fake implementation of the DNSWorker class for testing purposes.
    """
    def __init__(self):
        super().__init__()
        
    def start_discovery(self):
            # Start the Zeroconf service browser to discover KICK-robots on the local network.
            self.browser = FakemDNSBrowser(self.zeroconf, "_kickbot._tcp.local.", handlers=[self.on_service_state_change])
    