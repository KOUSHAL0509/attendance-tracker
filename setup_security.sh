#!/bin/bash
# Security Setup Script for Attendance Optimizer

echo "🔒 Security Setup for Attendance Optimizer"
echo "=========================================="
echo ""

# Generate SECRET_KEY
echo "📝 Generating SECRET_KEY..."
SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📄 Creating .env file..."
    cat > .env << EOF
# Security Configuration - AUTO-GENERATED
# Generated on: $(date)

# Flask Secret Key (KEEP THIS SECRET!)
SECRET_KEY=$SECRET_KEY

# Rate Limiting Configuration
RATE_LIMIT_ENABLED=true
MAX_LOGIN_ATTEMPTS=5
LOGIN_WINDOW_SECONDS=300

# Session Configuration
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_HTTPONLY=true
SESSION_COOKIE_SAMESITE=Strict
PERMANENT_SESSION_LIFETIME=3600

# Environment
FLASK_ENV=production
FLASK_DEBUG=false

# API Keys
OPENWEATHER_API_KEY=your_api_key_here
EOF
    echo "✅ .env file created!"
else
    echo "⚠️  .env file already exists. Skipping..."
fi

# Set proper permissions
echo "🔐 Setting file permissions..."
chmod 600 .env
chmod 600 security.env.template 2>/dev/null || true

# Create logs directory
if [ ! -d logs ]; then
    echo "📁 Creating logs directory..."
    mkdir -p logs
    touch logs/security.log
    touch logs/access.log
    chmod 700 logs
fi

echo ""
echo "✅ Security setup complete!"
echo ""
echo "📋 Next Steps:"
echo "1. Review and update .env file with your API keys"
echo "2. Never commit .env to version control"
echo "3. Use environment variables in production"
echo "4. Enable HTTPS in production"
echo "5. Review SECURITY.md for more details"
echo ""
echo "🔑 Your SECRET_KEY has been generated and saved to .env"
echo "⚠️  KEEP THIS SECRET! Never share or commit to Git"
echo ""
