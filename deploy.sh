#!/bin/bash

echo "🚀 MITS Attendance Optimizer - Deployment Script"
echo "================================================"
echo ""

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo "❌ Git is not installed. Please install git first."
    exit 1
fi

# Check if we're in the right directory
if [ ! -f "app.py" ]; then
    echo "❌ app.py not found. Please run this script from the project root."
    exit 1
fi

echo "✅ Pre-flight checks passed"
echo ""

# Initialize git if not already initialized
if [ ! -d ".git" ]; then
    echo "📦 Initializing Git repository..."
    git init
    echo "✅ Git initialized"
else
    echo "✅ Git already initialized"
fi

# Add all files
echo "📝 Adding files to Git..."
git add .
echo "✅ Files added"

# Commit
echo "💾 Creating commit..."
read -p "Enter commit message (default: Initial deployment): " COMMIT_MSG
COMMIT_MSG=${COMMIT_MSG:-"Initial deployment - MITS Attendance Optimizer"}
git commit -m "$COMMIT_MSG"
echo "✅ Committed"

# Check if remote exists
if git remote get-url origin &> /dev/null; then
    echo "✅ Git remote already configured"
else
    echo ""
    echo "📡 Configure Git Remote"
    echo "----------------------"
    echo "1. Go to https://github.com/new"
    echo "2. Create a new repository (e.g., 'mits-attendance-optimizer')"
    echo "3. Copy the repository URL"
    echo ""
    read -p "Enter your GitHub repository URL: " REPO_URL
    git remote add origin "$REPO_URL"
    echo "✅ Remote added"
fi

# Push to GitHub
echo ""
echo "🚀 Pushing to GitHub..."
git branch -M main
git push -u origin main

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ SUCCESS! Code pushed to GitHub"
    echo ""
    echo "🎯 Next Steps:"
    echo "-------------"
    echo "1. Go to https://render.com"
    echo "2. Sign up / Log in"
    echo "3. Click 'New' → 'Blueprint'"
    echo "4. Connect your GitHub repository"
    echo "5. Render will auto-detect render.yaml"
    echo "6. Click 'Apply'"
    echo ""
    echo "⏱️  Deployment takes ~5-10 minutes"
    echo "🌐 You'll get a URL like: https://mits-attendance-optimizer.onrender.com"
    echo ""
    echo "💰 Cost: $35/month (or free tier for testing)"
    echo "👥 Capacity: 500-1000+ concurrent users"
    echo ""
    echo "📖 See DEPLOYMENT_GUIDE.md for detailed instructions"
    echo ""
else
    echo ""
    echo "❌ Push failed. Common issues:"
    echo "  - Check if repository exists on GitHub"
    echo "  - Verify you have write access"
    echo "  - Try: git push -u origin main --force"
    echo ""
fi
