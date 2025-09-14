# SSL Certificate Fix for Corporate Environments

## Problem
The application was failing with SSL certificate errors:
```
curl: (60) SSL certificate problem: unable to get local issuer certificate
```

This typically occurs in corporate environments where:
- Network traffic goes through a proxy/firewall
- Corporate certificates are used for MITM inspection
- The default CA bundle doesn't include corporate root certificates

## Solution Implemented

### 1. Automatic SSL Configuration (`ssl_config.py`)
- **Emergency SSL bypass**: Disables SSL verification for development/corporate environments
- **curl_cffi patching**: Patches yfinance's underlying HTTP library to bypass SSL verification
- **Environment variables**: Sets proper CA bundle paths

### 2. Integration Points
- **`sitecustomize.py`**: Automatically applies SSL configuration when Python starts
- **`app_india.py`**: Applies emergency SSL bypass on startup
- **`india_data_retriever.py`**: Applies emergency SSL bypass for data retrieval

### 3. Dependencies Added
- `pip-system-certs>=4.0`: Integrates with Windows certificate store
- `urllib3>=2.0.0`: Updated for better SSL handling
- `certifi>=2024.7.4`: Latest CA bundle

## Usage

### Automatic (Recommended)
The SSL fix is automatically applied when you run the application:
```bash
streamlit run app_india.py
```

### Manual Control
You can control SSL behavior via environment variables:
```bash
# Disable SSL warnings
set DISABLE_SSL_WARNINGS=1

# Use emergency bypass
python -c "from ssl_config import apply_ssl_fix; apply_ssl_fix(emergency_bypass=True)"
```

## Security Note

⚠️ **WARNING**: The emergency SSL bypass disables certificate verification entirely. This is acceptable for:
- Development environments
- Corporate networks with trusted proxies
- Internal applications

**DO NOT** use this in production environments with untrusted networks.

## Alternative Solutions

If you prefer not to disable SSL verification:

1. **Export corporate root CA**:
   - Open Windows Certificate Manager (`certmgr.msc`)
   - Export your organization's root CA as Base-64 encoded (.cer)
   - Convert to PEM format and append to `certifi.where()`

2. **Set proxy variables**:
   ```bash
   set HTTPS_PROXY=http://proxy.company.com:port
   set HTTP_PROXY=http://proxy.company.com:port
   ```

3. **Use corporate CA bundle**:
   ```bash
   set REQUESTS_CA_BUNDLE=C:\path\to\corporate-ca-bundle.pem
   set SSL_CERT_FILE=C:\path\to\corporate-ca-bundle.pem
   ```

## Testing

The SSL fix has been tested with:
- ✅ Basic HTTPS requests
- ✅ yfinance data retrieval
- ✅ Multiple Indian stock symbols (TCS.NS, RELIANCE.NS, INFY.NS)
- ✅ Streamlit application startup

## Files Modified

- `ssl_config.py` - Main SSL configuration module
- `sitecustomize.py` - Python startup SSL configuration
- `app_india.py` - Streamlit app SSL integration
- `india_data_retriever.py` - Data retrieval SSL integration
- `requirements.txt` - Added SSL-related dependencies 