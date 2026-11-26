# 🔒 Security Features Documentation

## Overview
This application implements multiple layers of security to protect APIs and user data from unauthorized access and attacks.

---

## 🛡️ Security Features Implemented

### 1. **HTTP Security Headers**
Automatically added to all responses:

- **X-Frame-Options**: Prevents clickjacking attacks
- **X-Content-Type-Options**: Prevents MIME type sniffing
- **X-XSS-Protection**: Enables browser XSS protection
- **Strict-Transport-Security**: Forces HTTPS connections
- **Content-Security-Policy**: Restricts resource loading to trusted sources only
- **Referrer-Policy**: Controls referrer information
- **Permissions-Policy**: Disables unnecessary browser features

### 2. **Rate Limiting**
Prevents API abuse and DDoS attacks:

| Endpoint | Limit | Window |
|----------|-------|--------|
| `/api/gems-scrape` (Login) | 5 requests | 5 minutes |
| `/api/bunk-calc` | 30 requests | 1 minute |
| `/api/bunk-advice` | 30 requests | 1 minute |
| `/api/attendance/mark` | 50 requests | 1 minute |

**How it works:**
- Tracks requests per IP address
- Returns `429 Too Many Requests` when limit exceeded
- Includes `retry_after` in response

### 3. **Session Management**
Secure session handling:

- **Secret Key**: Random 64-character secret key for session encryption
- **Session Cookies**: HTTPOnly, Secure, SameSite=Strict
- **User Authentication**: Session-based authentication after login
- **Auto-logout**: Sessions expire after inactivity

### 4. **CSRF Protection**
Prevents Cross-Site Request Forgery:

- CSRF tokens generated for each session
- Available via `/api/get-csrf-token` endpoint
- Must be included in state-changing requests
- Tokens validated on server side

### 5. **Input Sanitization**
Protects against injection attacks:

- All user inputs are sanitized
- Maximum length validation (1000 characters)
- Special characters stripped
- Username/password limited to 50 characters

### 6. **Request Signature Validation** (Optional)
For critical APIs:

- HMAC-SHA256 signatures
- Prevents request tampering
- Can be enabled for specific endpoints

---

## 🔐 Security Best Practices

### For Deployment:

1. **Generate a Strong Secret Key**
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   Add to environment: `export SECRET_KEY="your-generated-key"`

2. **Enable HTTPS**
   - Use SSL/TLS certificates
   - Force HTTPS redirects
   - Update CSP headers if needed

3. **Environment Variables**
   - Never commit `.env` file
   - Use environment variables for secrets
   - Copy `security.env.template` to `.env`

4. **Disable Debug Mode**
   ```python
   app.run(debug=False)
   ```

5. **Use Production WSGI Server**
   ```bash
   gunicorn -w 4 -b 0.0.0.0:8080 app:app
   ```

---

## 🚨 Attack Prevention

### Prevented Attacks:

✅ **SQL Injection** - Input sanitization + parameterized queries  
✅ **XSS (Cross-Site Scripting)** - CSP headers + input sanitization  
✅ **CSRF (Cross-Site Request Forgery)** - CSRF tokens  
✅ **Clickjacking** - X-Frame-Options header  
✅ **DDoS** - Rate limiting per IP  
✅ **Brute Force** - Login rate limiting (5 attempts per 5 min)  
✅ **Session Hijacking** - Secure, HTTPOnly cookies  
✅ **Man-in-the-Middle** - HSTS header (HTTPS enforcement)  
✅ **API Scraping** - Rate limiting + session validation  
✅ **Injection Attacks** - Input sanitization + length limits  

---

## 📊 Monitoring & Logging

### Security Events Logged:

- Failed login attempts (with IP)
- Rate limit violations
- Invalid CSRF tokens
- Suspicious input patterns

### Check Logs:
```bash
tail -f logs/security.log
```

---

## 🔧 Configuration

### Rate Limit Adjustment:
```python
@rate_limit(max_requests=10, window_seconds=60)
```

### Session Configuration:
```python
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 3600
```

### CSP Customization:
Edit the CSP header in `set_security_headers()` function.

---

## 🧪 Testing Security

### Test Rate Limiting:
```bash
for i in {1..10}; do curl -X POST http://localhost:8080/api/gems-scrape; done
```

### Test CSRF Protection:
```bash
curl -X POST http://localhost:8080/api/attendance/mark \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test"}'
```

### Check Security Headers:
```bash
curl -I https://your-domain.com
```

---

## 📝 Security Checklist

Before deploying to production:

- [ ] Generate and set SECRET_KEY
- [ ] Enable HTTPS with SSL certificate
- [ ] Set debug=False
- [ ] Review and restrict CORS settings
- [ ] Configure firewall rules
- [ ] Set up log monitoring
- [ ] Test rate limiting
- [ ] Verify CSRF protection
- [ ] Check security headers
- [ ] Backup strategy in place
- [ ] Update dependencies regularly
- [ ] Review and rotate API keys

---

## 🆘 Security Incident Response

If you detect suspicious activity:

1. **Immediately** change SECRET_KEY
2. Clear all sessions: `rm -rf flask_session/*`
3. Review logs for breach indicators
4. Update rate limits if needed
5. Block suspicious IPs via firewall
6. Rotate API keys
7. Notify users if data compromised

---

## 📚 Additional Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [Flask Security Best Practices](https://flask.palletsprojects.com/en/2.3.x/security/)
- [Content Security Policy Guide](https://content-security-policy.com/)

---

## 🔄 Updates

**Last Updated**: November 14, 2025  
**Security Review**: Pending  
**Next Review**: Every 3 months

---

## ⚠️ Disclaimer

While this implementation provides robust security, no system is 100% secure. Always:
- Keep dependencies updated
- Monitor logs regularly
- Perform security audits
- Follow security best practices
- Stay informed about new vulnerabilities
