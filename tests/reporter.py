"""
Test Reporter
Generates detailed test reports in JSON and Markdown formats
"""
import json
from datetime import datetime
from typing import List, Dict
from pathlib import Path


class TestReporter:
    """Generate comprehensive test reports"""
    
    def __init__(self):
        self.report_data = {
            "execution_summary": {},
            "functional_results": {},
            "business_logic_results": [],
            "security_results": [],
            "concurrency_results": [],
            "database_integrity_results": [],
            "adversarial_results": [],
            "performance_results": {},
            "error_analysis": {},
            "bottleneck_analysis": {},
            "final_assessment": {}
        }
    
    def generate_report(self, 
                      business_results: List[Dict],
                      security_results: List[Dict],
                      concurrency_results: List[Dict],
                      db_results: List[Dict],
                      performance_results: Tuple[List[Dict], Dict],
                      adversarial_results: List[Dict],
                      start_time: datetime,
                      end_time: datetime) -> Dict:
        """Generate complete test report"""
        
        self.report_data["execution_summary"] = {
            "project": "Ticketmaster",
            "target_environment": "http://127.0.0.1:8000",
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "total_duration_seconds": (end_time - start_time).total_seconds()
        }
        
        # Calculate totals
        all_results = business_results + security_results + concurrency_results + db_results + adversarial_results
        total_tests = len(all_results)
        passed = sum(1 for r in all_results if r["passed"])
        failed = sum(1 for r in all_results if r["passed"] == False)
        passed_percentage = (passed / total_tests * 100) if total_tests > 0 else 0
        
        self.report_data["functional_results"] = {
            "total_tests": total_tests,
            "passed": passed,
            "failed": failed,
            "pass_percentage": round(passed_percentage, 2)
        }
        
        self.report_data["business_logic_results"] = business_results
        self.report_data["security_results"] = security_results
        self.report_data["concurrency_results"] = concurrency_results
        self.report_data["database_integrity_results"] = db_results
        self.report_data["adversarial_results"] = adversarial_results
        
        # Performance results
        perf_results, perf_metrics = performance_results
        self.report_data["performance_results"] = {
            "test_results": perf_results,
            "metrics": perf_metrics
        }
        
        # Error analysis
        failed_tests = [r for r in all_results if not r["passed"]]
        error_categories = {}
        for test in failed_tests:
            category = test["test_name"].split(" - ")[0]
            error_categories[category] = error_categories.get(category, 0) + 1
        
        self.report_data["error_analysis"] = {
            "total_failures": len(failed_tests),
            "by_category": error_categories,
            "failed_tests": failed_tests
        }
        
        # Bottleneck analysis
        if perf_metrics.get("heavy_load"):
            heavy_load = perf_metrics["heavy_load"]
            if heavy_load.get("avg_latency_ms", 0) > 1000:
                self.report_data["bottleneck_analysis"] = {
                    "identified": True,
                    "description": "High latency under heavy load",
                    "evidence": f"Avg latency: {heavy_load.get('avg_latency_ms', 0):.2f}ms"
                }
            else:
                self.report_data["bottleneck_analysis"] = {
                    "identified": False,
                    "description": "No bottlenecks detected"
                }
        
        # Final assessment
        critical_failures = [r for r in security_results if not r["passed"]]
        if critical_failures:
            self.report_data["final_assessment"] = {
                "overall_status": "CRITICAL",
                "security_failures": len(critical_failures),
                "recommendation": "Fix security issues immediately"
            }
        elif failed > 0:
            self.report_data["final_assessment"] = {
                "overall_status": "FAILED",
                "failures": failed,
                "recommendation": "Fix failed tests before production"
            }
        else:
            self.report_data["final_assessment"] = {
                "overall_status": "PASSED",
                "recommendation": "System is ready for production"
            }
        
        return self.report_data
    
    def save_json_report(self, output_path: str = "test_report.json"):
        """Save report as JSON"""
        with open(output_path, "w") as f:
            json.dump(self.report_data, f, indent=2)
        print(f"JSON report saved to {output_path}")
    
    def save_markdown_report(self, output_path: str = "test_report.md"):
        """Save report as Markdown"""
        summary = self.report_data["execution_summary"]
        functional = self.report_data["functional_results"]
        assessment = self.report_data["final_assessment"]
        
        md = f"""# Ticketmaster Test Report

## Execution Summary
- **Project**: {summary['project']}
- **Environment**: {summary['target_environment']}
- **Start Time**: {summary['start_time']}
- **End Time**: {summary['end_time']}
- **Duration**: {summary['total_duration_seconds']:.2f} seconds

## Functional Results
- **Total Tests**: {functional['total_tests']}
- **Passed**: {functional['passed']}
- **Failed**: {functional['failed']}
- **Pass Rate**: {functional['pass_percentage']}%

## Business Logic Tests
"""
        for result in self.report_data["business_logic_results"]:
            status = "[PASS]" if result["passed"] else "[FAIL]"
            md += f"- {status} - {result['test_name']}: {result['details']}\n"
        
        md += "\n## Security Tests\n"
        for result in self.report_data["security_results"]:
            status = "[PASS]" if result["passed"] else "[FAIL]"
            md += f"- {status} - {result['test_name']}: {result['details']}\n"
        
        md += "\n## Concurrency Tests\n"
        for result in self.report_data["concurrency_results"]:
            status = "[PASS]" if result["passed"] else "[FAIL]"
            md += f"- {status} - {result['test_name']}: {result['details']}\n"
        
        md += "\n## Database Integrity Tests\n"
        for result in self.report_data["database_integrity_results"]:
            status = "[PASS]" if result["passed"] else "[FAIL]"
            md += f"- {status} - {result['test_name']}: {result['details']}\n"
        
        md += "\n## Adversarial Tests\n"
        for result in self.report_data["adversarial_results"]:
            status = "[PASS]" if result["passed"] else "[FAIL]"
            md += f"- {status} - {result['test_name']}: {result['details']}\n"
        
        md += "\n## Performance Results\n"
        if self.report_data["performance_results"]["metrics"]:
            metrics = self.report_data["performance_results"]["metrics"]
            md += f"- **Baseline**: Avg {metrics.get('baseline', {}).get('avg_latency_ms', 0):.2f}ms\n"
            md += f"- **Normal Load**: {metrics.get('normal_load', {}).get('successful', 0)}/{metrics.get('normal_load', {}).get('users', 0)} succeeded\n"
            md += f"- **Heavy Load**: {metrics.get('heavy_load', {}).get('successful', 0)}/{metrics.get('heavy_load', {}).get('users', 0)} succeeded\n"
            md += f"- **Stress Test**: {metrics.get('stress_test', {}).get('successful', 0)}/{metrics.get('stress_test', {}).get('users', 0)} succeeded\n"
        
        md += f"\n## Final Assessment\n"
        md += f"- **Status**: {assessment['overall_status']}\n"
        md += f"- **Recommendation**: {assessment['recommendation']}\n"
        
        with open(output_path, "w") as f:
            f.write(md)
        print(f"Markdown report saved to {output_path}")
