"""
Performance and Load Testing
Tests application performance under various load conditions
"""
import asyncio
import httpx
import time
from typing import List, Dict
from statistics import median, mean
from tests.simulated_user import SimulatedUser, UserFactory
from tests.test_data import TestDataGenerator
from tests.authentication import AuthenticationManager
from tests.config import config


class PerformanceTest:
    """Test application performance under load"""
    
    def __init__(self):
        self.auth_manager = AuthenticationManager()
        self.data_generator = TestDataGenerator()
        self.results: List[Dict] = []
        self.metrics: Dict = {}
    
    def record_result(self, test_name: str, passed: bool, details: str = ""):
        """Record a test result"""
        self.results.append({
            "test_name": test_name,
            "passed": passed,
            "details": details,
            "timestamp": None
        })
    
    async def measure_endpoint_performance(self, method: str, endpoint: str, 
                                         user: SimulatedUser, payload: Dict = None,
                                         iterations: int = 100) -> Dict:
        """Measure performance of an endpoint"""
        latencies = []
        success_count = 0
        error_count = 0
        status_codes = {}
        
        for i in range(iterations):
            start_time = time.perf_counter()
            try:
                if method == "GET":
                    response = await user.client.get(f"{config.base_url}{endpoint}")
                elif method == "POST":
                    response = await user.client.post(f"{config.base_url}{endpoint}", json=payload)
                elif method == "PUT":
                    response = await user.client.put(f"{config.base_url}{endpoint}", json=payload)
                
                end_time = time.perf_counter()
                latency_ms = (end_time - start_time) * 1000
                latencies.append(latency_ms)
                
                if response.status_code < 400:
                    success_count += 1
                else:
                    error_count += 1
                
                status_codes[response.status_code] = status_codes.get(response.status_code, 0) + 1
                
            except Exception as e:
                end_time = time.perf_counter()
                latency_ms = (end_time - start_time) * 1000
                latencies.append(latency_ms)
                error_count += 1
        
        if latencies:
            latencies.sort()
            return {
                "total_requests": iterations,
                "successful_requests": success_count,
                "failed_requests": error_count,
                "error_rate": (error_count / iterations) * 100,
                "avg_latency_ms": mean(latencies),
                "median_latency_ms": median(latencies),
                "p90_latency_ms": latencies[int(len(latencies) * 0.9)] if latencies else 0,
                "p95_latency_ms": latencies[int(len(latencies) * 0.95)] if latencies else 0,
                "p99_latency_ms": latencies[int(len(latencies) * 0.99)] if latencies else 0,
                "min_latency_ms": min(latencies),
                "max_latency_ms": max(latencies),
                "status_codes": status_codes,
                "throughput_rps": iterations / (sum(latencies) / 1000) if latencies else 0
            }
        else:
            return {"error": "No measurements collected"}
    
    async def test_baseline_performance(self) -> Tuple[bool, str]:
        """Test baseline performance with single user"""
        user = UserFactory.create_user("perf_baseline_1")
        await self.auth_manager.register_user(user)
        
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        
        metrics = await self.measure_endpoint_performance(
            "POST", "/add_venues", user, venue_data, iterations=50
        )
        
        await user.close()
        
        self.metrics["baseline"] = metrics
        
        if metrics.get("error_rate", 100) < 5:
            self.record_result("Baseline Performance", True, 
                            f"Avg: {metrics.get('avg_latency_ms', 0):.2f}ms, Error rate: {metrics.get('error_rate', 0):.2f}%")
            return True, f"Avg: {metrics.get('avg_latency_ms', 0):.2f}ms"
        else:
            self.record_result("Baseline Performance", False, f"Error rate: {metrics.get('error_rate', 0):.2f}%")
            return False, f"Error rate: {metrics.get('error_rate', 0):.2f}%"
    
    async def test_normal_load(self) -> Tuple[bool, str]:
        """Test performance under normal load (20 concurrent users)"""
        users = UserFactory.create_users(20)
        
        # Register all users
        for user in users:
            await self.auth_manager.register_user(user)
        
        # Concurrent venue creation
        async def create_venue(user):
            venue_data = self.data_generator.generate_venue_data(user_id=1)
            start = time.perf_counter()
            try:
                response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
                end = time.perf_counter()
                return (end - start) * 1000, response.status_code
            except Exception as e:
                return -1, 500
        
        start_time = time.perf_counter()
        tasks = [create_venue(user) for user in users]
        results = await asyncio.gather(*tasks)
        end_time = time.perf_counter()
        
        # Close all users
        for user in users:
            await user.close()
        
        latencies = [r[0] for r in results if r[0] > 0]
        successes = sum(1 for _, status in results if status == 200)
        
        if latencies:
            total_duration = (end_time - start_time) * 1000
            self.metrics["normal_load"] = {
                "users": 20,
                "successful": successes,
                "total": len(results),
                "avg_latency_ms": mean(latencies),
                "throughput_rps": successes / (total_duration / 1000)
            }
            
            if successes >= 18:  # 90% success rate
                self.record_result("Normal Load Performance", True, 
                                f"18/20 succeeded, Avg: {mean(latencies):.2f}ms")
                return True, f"18/20 succeeded"
            else:
                self.record_result("Normal Load Performance", False, f"{successes}/20 succeeded")
                return False, f"{successes}/20 succeeded"
        else:
            self.record_result("Normal Load Performance", False, "No valid measurements")
            return False, "No valid measurements"
    
    async def test_heavy_load(self) -> Tuple[bool, str]:
        """Test performance under heavy load (50 concurrent users)"""
        users = UserFactory.create_users(50)
        
        # Register all users
        for user in users:
            await self.auth_manager.register_user(user)
        
        # Concurrent venue viewing
        async def view_venues(user):
            start = time.perf_counter()
            try:
                response = await user.client.get(f"{config.base_url}/view_your_venues")
                end = time.perf_counter()
                return (end - start) * 1000, response.status_code
            except Exception as e:
                return -1, 500
        
        start_time = time.perf_counter()
        tasks = [view_venues(user) for user in users]
        results = await asyncio.gather(*tasks)
        end_time = time.perf_counter()
        
        # Close all users
        for user in users:
            await user.close()
        
        latencies = [r[0] for r in results if r[0] > 0]
        successes = sum(1 for _, status in results if status == 200)
        
        if latencies:
            total_duration = (end_time - start_time) * 1000
            self.metrics["heavy_load"] = {
                "users": 50,
                "successful": successes,
                "total": len(results),
                "avg_latency_ms": mean(latencies),
                "throughput_rps": successes / (total_duration / 1000)
            }
            
            if successes >= 45:  # 90% success rate
                self.record_result("Heavy Load Performance", True, 
                                f"{successes}/50 succeeded, Avg: {mean(latencies):.2f}ms")
                return True, f"{successes}/50 succeeded"
            else:
                self.record_result("Heavy Load Performance", False, f"{successes}/50 succeeded")
                return False, f"{successes}/50 succeeded"
        else:
            self.record_result("Heavy Load Performance", False, "No valid measurements")
            return False, "No valid measurements"
    
    async def test_stress_test(self) -> Tuple[bool, str]:
        """Stress test with 100 concurrent users"""
        users = UserFactory.create_users(100)
        
        # Register all users
        for user in users:
            await self.auth_manager.register_user(user)
        
        # Concurrent protected route access
        async def protected_access(user):
            start = time.perf_counter()
            try:
                response = await user.client.get(f"{config.base_url}/protected")
                end = time.perf_counter()
                return (end - start) * 1000, response.status_code
            except Exception as e:
                return -1, 500
        
        start_time = time.perf_counter()
        tasks = [protected_access(user) for user in users]
        results = await asyncio.gather(*tasks)
        end_time = time.perf_counter()
        
        # Close all users
        for user in users:
            await user.close()
        
        latencies = [r[0] for r in results if r[0] > 0]
        successes = sum(1 for _, status in results if status == 200)
        
        if latencies:
            total_duration = (end_time - start_time) * 1000
            self.metrics["stress_test"] = {
                "users": 100,
                "successful": successes,
                "total": len(results),
                "avg_latency_ms": mean(latencies),
                "throughput_rps": successes / (total_duration / 1000)
            }
            
            if successes >= 90:  # 90% success rate
                self.record_result("Stress Test Performance", True, 
                                f"{successes}/100 succeeded, Avg: {mean(latencies):.2f}ms")
                return True, f"{successes}/100 succeeded"
            else:
                self.record_result("Stress Test Performance", False, f"{successes}/100 succeeded")
                return False, f"{successes}/100 succeeded"
        else:
            self.record_result("Stress Test Performance", False, "No valid measurements")
            return False, "No valid measurements"
    
    async def run_all_tests(self) -> Tuple[List[Dict], Dict]:
        """Run all performance tests"""
        print("Running Performance Tests...")
        
        tests = [
            self.test_baseline_performance(),
            self.test_normal_load(),
            self.test_heavy_load(),
            self.test_stress_test(),
        ]
        
        results = await asyncio.gather(*tests)
        
        return self.results, self.metrics
