#!/usr/bin/env python3
"""
Test runner script for Modish Mix Store Backend
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"\n🔄 {description}...")
    print(f"Command: {command}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        if result.stdout:
            print("Output:", result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed with exit code {e.returncode}")
        if e.stdout:
            print("Stdout:", e.stdout)
        if e.stderr:
            print("Stderr:", e.stderr)
        return False

def main():
    """Main test runner function"""
    print("🧪 Modish Mix Store Backend - Test Runner")
    print("=" * 50)
    
    # Check if we're in the right directory
    if not Path("app").exists():
        print("❌ Error: Please run this script from the backend directory")
        sys.exit(1)
    
    # Install test dependencies if needed
    if not Path("requirements-test.txt").exists():
        print("❌ Error: requirements-test.txt not found")
        sys.exit(1)
    
    # Install test dependencies
    if not run_command("pip install -r requirements-test.txt", "Installing test dependencies"):
        print("❌ Failed to install test dependencies")
        sys.exit(1)
    
    # Run linting and code quality checks
    print("\n🔍 Running code quality checks...")
    
    # Check if black is available
    try:
        subprocess.run(["black", "--version"], check=True, capture_output=True)
        run_command("black --check app tests", "Code formatting check (black)")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️  black not available, skipping code formatting check")
    
    # Check if flake8 is available
    try:
        subprocess.run(["flake8", "--version"], check=True, capture_output=True)
        run_command("flake8 app tests --max-line-length=100 --ignore=E501,W503", "Code quality check (flake8)")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️  flake8 not available, skipping code quality check")
    
    # Run unit tests
    print("\n🧪 Running unit tests...")
    if not run_command("python -m pytest tests/unit -v --tb=short", "Unit tests"):
        print("❌ Unit tests failed")
        sys.exit(1)
    
    # Run integration tests (if any)
    print("\n🔗 Running integration tests...")
    if Path("tests/integration").exists() and any(Path("tests/integration").iterdir()):
        if not run_command("python -m pytest tests/integration -v --tb=short", "Integration tests"):
            print("❌ Integration tests failed")
            sys.exit(1)
    else:
        print("ℹ️  No integration tests found, skipping")
    
    # Run API tests (if any)
    print("\n🌐 Running API tests...")
    if Path("tests/api").exists() and any(Path("tests/api").iterdir()):
        if not run_command("python -m pytest tests/api -v --tb=short", "API tests"):
            print("❌ API tests failed")
            sys.exit(1)
    else:
        print("ℹ️  No API tests found, skipping")
    
    # Generate coverage report
    print("\n📊 Generating coverage report...")
    run_command("python -m pytest --cov=app --cov-report=html --cov-report=term-missing", "Coverage report")
    
    # Run performance tests (if any)
    print("\n⚡ Running performance tests...")
    if Path("tests/performance").exists() and any(Path("tests/performance").iterdir()):
        if not run_command("python -m pytest tests/performance -v --tb=short", "Performance tests"):
            print("❌ Performance tests failed")
            sys.exit(1)
    else:
        print("ℹ️  No performance tests found, skipping")
    
    print("\n🎉 All tests completed!")
    print("\n📁 Test results:")
    print("   - Coverage report: htmlcov/index.html")
    print("   - Test reports: .pytest_cache/")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
