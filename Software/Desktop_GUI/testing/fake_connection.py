
from connection import RobotAvailabilityMonitor, DNSWorker, RobotProfileManager, RobotProfile
from time import sleep


class FakeAvailabilityMonitor(RobotAvailabilityMonitor):
    """
    A fake implementation of the RobotAvailabilityMonitor class for testing purposes.
    """
    def __init__(self, profile: RobotProfile):
        super().__init__(profile)
        
    
    def track_availability(self, fast_interval=0.5, slow_interval=7.0, warmup=2.0):
        
            self.bridge_available.emit(self.profile.hostname, True)
            # was_available = False
            # self.profile.bridge_available = True  # Assume available until proven otherwise
            
            # while self.profile.bridge_available:  # tracking-lifetime condition still TBD, per earlier
            #     # Simulate availability changes for testing
            #     if not was_available:
            #         was_available = True
            #         self.profile.bridge_available = True
            #         self.bridge_available.emit(self.profile.hostname, True)
            #     else:
            #         was_available = False
            #         self.profile.bridge_available = False
            #         self.bridge_available.emit(self.profile.hostname, False)
                    
    #Stop method inherited from RobotAvailabilityMonitor, no need to override
            
    
        
class FakeDNSWorker(DNSWorker):
    
    """
    A fake implementation of the DNSWorker class for testing purposes.
    """
    def __init__(self, parent = None):
        super().__init__(parent)
        
    def start_discovery(self):
            # Fake the discovery process. 
            # Normally this involves zeroconf, but no need for a robot that isn't real.
            hostname = "fakekick_test_01"
            port = 9090
            self.device_info[hostname] = {'ip_address': '127.0.0.1', 'port': port}
            
            print(f"Discovered robot: {hostname}:{port}")
            self.device_discovered.emit(hostname)  # Emit signal to notify that a new robot has been discovered
            
    # Window closing behavior still governed by parent class, still need to do so because parent class still creates 
    # a zeroconf instance
            
    
    