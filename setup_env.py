#!/usr/bin/env python3
"""
Environment Setup Script for Modish Mix Store Backend
This script helps you set up your local development environment
"""

import os
import secrets
import shutil
from pathlib import Path

def main():
    """Main setup function"""
    print("🌍 Modish Mix Store - Environment Setup")
    print("=" * 50)
    
    # Check if .env already exists
    env_file = Path(".env")
    if env_file.exists():
        print("⚠️  .env file already exists!")
        response = input("Do you want to overwrite it? (y/N): ").lower()
        if response != 'y':
            print("Setup cancelled. Your existing .env file is preserved.")
            return
    
    # Check if env.local.example exists
    example_file = Path("env.local.example")
    if not example_file.exists():
        print("❌ env.local.example not found!")
        print("Please ensure the example file exists before running this script.")
        return
    
    try:
        # Copy example file to .env
        shutil.copy(example_file, env_file)
        print("✅ Created .env file from env.local.example")
        
        # Generate a strong secret key
        secret_key = secrets.token_urlsafe(32)
        
        # Read the .env file
        with open(env_file, 'r') as f:
            content = f.read()
        
        # Replace placeholder secret key
        content = content.replace(
            "dev-secret-key-change-in-production-make-it-long-and-random",
            secret_key
        )
        
        # Write updated content
        with open(env_file, 'w') as f:
            f.write(content)
        
        print("✅ Generated strong SECRET_KEY")
        print("✅ Environment file setup complete!")
        
        # Show next steps
        print("\n📋 Next Steps:")
        print("1. Review and customize your .env file:")
        print(f"   nano {env_file}")
        print("\n2. Start PostgreSQL container:")
        print("   docker-compose up -d postgres")
        print("\n3. Test database connection:")
        print("   docker exec -it modish_mix_postgres psql -U postgres -d modish_mix -c 'SELECT 1;'")
        print("\n4. Start your application:")
        print("   python -m uvicorn app.main:app --reload")
        
        print("\n🔒 Security Note:")
        print(f"- Your .env file contains sensitive information")
        print(f"- It's automatically added to .gitignore")
        print(f"- Never commit this file to version control!")
        
    except Exception as e:
        print(f"❌ Error during setup: {e}")
        print("Please check file permissions and try again.")

if __name__ == "__main__":
    main()
