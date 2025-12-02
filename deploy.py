#!/usr/bin/env python3
"""
Deployment and automation script for Survival API
Helps with quick deployment and revenue generation
"""
import os
import sys
import subprocess
import requests
import time
from datetime import datetime

def check_dependencies():
    """Check if all required packages are installed"""
    try:
        import flask
        import flask_sqlalchemy
        import requests
        import PIL
        print("✅ All dependencies installed")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Run: pip install -r requirements.txt")
        return False

def setup_database():
    """Initialize the database"""
    from app import app, db
    with app.app_context():
        db.create_all()
        print("✅ Database initialized")

def test_api():
    """Test the API endpoints"""
    base_url = "http://localhost:5000"
    
    print("\n🧪 Testing API endpoints...")
    
    # Test registration
    try:
        response = requests.post(f"{base_url}/register", 
                               data={"email": f"test_{int(time.time())}@test.com"})
        if response.status_code in [200, 302]:
            print("✅ Registration endpoint working")
        else:
            print(f"⚠️  Registration returned: {response.status_code}")
    except Exception as e:
        print(f"❌ Registration test failed: {e}")
        return False
    
    print("✅ API is responding")
    return True

def generate_revenue_report():
    """Generate a revenue projection report"""
    print("\n📊 Revenue Projection for $10,000 in 72 hours:")
    print("=" * 50)
    
    scenarios = [
        ("Webhook Manager", 1.00, 10000),
        ("API Proxy", 0.10, 100000),
        ("Image Processing", 0.50, 20000),
        ("Data Transformation", 0.25, 40000),
        ("Mixed Services", 0.20, 50000),
    ]
    
    for service, price, requests in scenarios:
        revenue = price * requests
        req_per_hour = requests / 72
        print(f"\n{service}:")
        print(f"  Price: ${price:.2f} per request")
        print(f"  Requests needed: {requests:,}")
        print(f"  Revenue: ${revenue:,.2f}")
        print(f"  Requests/hour: {req_per_hour:.0f}")
    
    print("\n" + "=" * 50)
    print("\n💡 Tips to reach $10k:")
    print("  1. Deploy to production with public domain")
    print("  2. Market on Product Hunt, Reddit, Twitter")
    print("  3. Offer bulk pricing for enterprise")
    print("  4. Integrate with Zapier, Make.com")
    print("  5. Create affiliate program")
    print("  6. Target developers and businesses")

def main():
    print("🚀 Survival API Deployment Script")
    print("=" * 50)
    
    if len(sys.argv) < 2:
        print("\nUsage:")
        print("  python deploy.py check     - Check dependencies")
        print("  python deploy.py setup     - Setup database")
        print("  python deploy.py test      - Test API")
        print("  python deploy.py report    - Revenue projection")
        print("  python deploy.py all       - Run all checks")
        return
    
    command = sys.argv[1].lower()
    
    if command == "check":
        check_dependencies()
    elif command == "setup":
        if check_dependencies():
            setup_database()
    elif command == "test":
        test_api()
    elif command == "report":
        generate_revenue_report()
    elif command == "all":
        if check_dependencies():
            setup_database()
            print("\n⏳ Waiting 3 seconds for server to be ready...")
            time.sleep(3)
            test_api()
            generate_revenue_report()
    else:
        print(f"Unknown command: {command}")

if __name__ == "__main__":
    main()

