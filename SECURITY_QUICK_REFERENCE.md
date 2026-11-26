# 🔒 Security Quick Reference

## 🚀 Quick Setup

### 1. Run Security Setup
```bash
./setup_security.sh
```
This automatically generates:
- SECRET_KEY (64-character random key)
- .env file with security configuration
- logs/ directory

### 2. Update Environment Variables
Edit `.env` and add your API keys:
```bash
OPENWEATHER_API_KEY=your_actual_api_key
```

### 3. Deploy with Security
```bash
export FLASK_ENV=production
export FLASK_DEBUG=false
gunicorn -w 4 -b 0.0.0.0:8080 app:app
```

---

## 🛡️ Security Features Summary

| Feature | Status | Details |
|---------|--------|---------|
| **Rate Limiting** | ✅ ACTIVE | 5 login attempts per 5 min |
| **Security Headers** | ✅ ACTIVE | CSP, HSTS, X-Frame-Options |
| **CSRF Protection** | ✅ ACTIVE | Token-based validation |
| **Input Sanitization** | ✅ ACTIVE | Max 1000 chars, stripped |
| **Session Security** | ✅ ACTIVE | HTTPOnly, Secure cookies |
| **HTTPS Enforcement** | ✅ ACTIVE | HSTS header |

---

## 🔥 Rate Limits

| Endpoint | Limit | Window |
|----------|-------|--------|
| Login (`/api/gems-scrape`) | **5 requests** | 5 minutes |
| Bunk Calculator | **30 requests** | 1 minute |
| Bunk Advice | **30 requests** | 1 minute |
| Mark Attendance | **50 requests** | 1 minute |

**When limit exceeded:** Returns `429 Too Many Requests` with `retry_after` seconds.

---

## 🔐 Security Headers Enabled

```http
X-Frame-Options: SAMEORIGIN
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' ...
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: geolocation=(), microphone=(), camera=()
```

---

## 🚨 Attack Protection

| Attack Type | Protection |
|-------------|------------|
| **SQL Injection** | ✅ Input sanitization |
| **XSS** | ✅ CSP headers + sanitization |
| **CSRF** | ✅ CSRF tokens |
| **Clickjacking** | ✅ X-Frame-Options |
| **DDoS** | ✅ Rate limiting |
| **Brute Force** | ✅ Login throttling |
| **Session Hijacking** | ✅ Secure cookies |
| **MITM** | ✅ HSTS (HTTPS only) |
| **API Scraping** | ✅ Rate limits + sessions |

---

## ⚡ Quick Tests

### Test Rate Limiting
```bash
# Should fail after 5th attempt
for i in {1..10}; do 
  curl -X POST http://localhost:8080/api/gems-scrape \
    -H "Content-Type: application/json" \
    -d '{"username":"test","password":"test"}'
done
```

### Check Security Headers
```bash
curl -I https://your-domain.com
```

### Get CSRF Token
```bash
curl http://localhost:8080/api/get-csrf-token
```

---

## 📝 Production Checklist

Before deploying:

- [ ] Run `./setup_security.sh`
- [ ] Set `FLASK_ENV=production`
- [ ] Set `FLASK_DEBUG=false`
- [ ] Enable HTTPS (SSL certificate)
- [ ] Update SECRET_KEY in environment
- [ ] Add API keys to .env
- [ ] Never commit .env to Git
- [ ] Configure firewall rules
- [ ] Set up log monitoring
- [ ] Test all endpoints
- [ ] Verify rate limiting works
- [ ] Check security headers
- [ ] Update dependencies

---

## 🆘 Emergency Response

If under attack:

1. **Block IPs** (in firewall or via app)
   ```python
   BLOCKED_IPS = ['1.2.3.4', '5.6.7.8']
   ```

2. **Reduce Rate Limits** (in app.py)
   ```python
   @rate_limit(max_requests=3, window_seconds=600)  # Stricter
   ```

3. **Clear Sessions**
   ```bash
   rm -rf flask_session/*
   ```

4. **Rotate SECRET_KEY**
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   export SECRET_KEY="new-key-here"
   ```

5. **Check Logs**
   ```bash
   tail -f logs/security.log | grep "FAILED"
   ```

---

## 📊 Monitoring

### Check Failed Login Attempts
```bash
grep "Login failed" logs/security.log | tail -20
```

### Check Rate Limit Hits
```bash
grep "429" logs/access.log | wc -l
```

### Monitor Suspicious Activity
```bash
tail -f logs/security.log
```

---

## 🔄 Maintenance

### Update Dependencies
```bash
pip install -r requirements.txt --upgrade
```

### Rotate SECRET_KEY (Every 3 months)
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
# Update in .env
```

### Review Logs (Weekly)
```bash
./review_security_logs.sh
```

---

## 📚 Documentation

- Full details: `SECURITY.md`
- Environment template: `security.env.template`
- Setup script: `setup_security.sh`

---

## ⚠️ Important Notes

1. **Never commit .env** - It contains SECRET_KEY
2. **Use HTTPS in production** - Required for secure cookies
3. **Monitor logs regularly** - Detect attacks early
4. **Update dependencies** - Security patches
5. **Backup SECRET_KEY** - Store securely

---

**Last Updated**: November 14, 2025  
**Version**: 1.0.0  
**Status**: Production Ready ✅
