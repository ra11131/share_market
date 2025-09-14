"""
SSL Configuration for Corporate/Proxy Environments
This module provides SSL configuration fixes for yfinance and other HTTP libraries
"""
import os
import ssl
import certifi
import urllib3
from typing import Optional


def configure_ssl_for_corporate_env():
    """
    Configure SSL settings for corporate environments with proxy/MITM certificates
    """
    # Set CA bundle environment variables
    ca_path = certifi.where()
    os.environ['SSL_CERT_FILE'] = ca_path
    os.environ['REQUESTS_CA_BUNDLE'] = ca_path
    os.environ['CURL_CA_BUNDLE'] = ca_path
    
    # Try to use Windows certificate store
    try:
        import pip_system_certs.wrapt_requests
        # This makes Python trust Windows certificate store
    except ImportError:
        pass
    
    # Configure urllib3 SSL settings
    try:
        urllib3.util.ssl_.DEFAULT_CIPHERS += ':HIGH:!DH:!aNULL'
        urllib3.util.ssl_.DEFAULT_CIPHERS += ':ECDH+AESGCM:DH+AESGCM:ECDH+AES256:DH+AES256'
    except AttributeError:
        pass
    
    # Disable SSL warnings if requested
    if os.getenv('DISABLE_SSL_WARNINGS', '').lower() in ('1', 'true', 'yes'):
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def patch_yfinance_ssl():
    """
    Patch yfinance to use proper SSL configuration
    """
    try:
        import yfinance as yf
        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        
        # Create a custom session with SSL configuration
        session = requests.Session()
        
        # Use the CA bundle
        session.verify = os.environ.get('REQUESTS_CA_BUNDLE', certifi.where())
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set headers to avoid blocking
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # Monkey patch yfinance to use our session
        original_get = requests.get
        original_post = requests.post
        
        def patched_get(*args, **kwargs):
            kwargs.setdefault('verify', session.verify)
            kwargs.setdefault('headers', session.headers)
            return original_get(*args, **kwargs)
        
        def patched_post(*args, **kwargs):
            kwargs.setdefault('verify', session.verify)
            kwargs.setdefault('headers', session.headers)
            return original_post(*args, **kwargs)
        
        # Apply patches
        requests.get = patched_get
        requests.post = patched_post
        
        # Also patch the session in yfinance if accessible
        if hasattr(yf, 'utils') and hasattr(yf.utils, '_get_session'):
            yf.utils._get_session = lambda: session
            
    except ImportError:
        pass


def emergency_ssl_bypass():
    """
    Emergency SSL bypass for development/testing only
    WARNING: This disables SSL verification - use only as last resort
    """
    import warnings
    warnings.warn("SSL verification is disabled - use only for development!", UserWarning)
    
    # Disable SSL verification
    ssl._create_default_https_context = ssl._create_unverified_context
    
    # Disable urllib3 warnings
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    # Set environment variable to bypass SSL
    os.environ['PYTHONHTTPSVERIFY'] = '0'
    os.environ['CURL_CA_BUNDLE'] = ''
    
    # Patch curl_cffi to disable SSL verification
    try:
        import curl_cffi
        from curl_cffi import requests as curl_requests
        
        # Monkey patch curl_cffi session to disable SSL verification
        original_request = curl_requests.Session.request
        
        def patched_request(self, method, url, **kwargs):
            kwargs['verify'] = False
            return original_request(self, method, url, **kwargs)
        
        curl_requests.Session.request = patched_request
        
        # Also patch the module-level functions
        original_get = curl_requests.get
        original_post = curl_requests.post
        
        def patched_get(url, **kwargs):
            kwargs['verify'] = False
            return original_get(url, **kwargs)
            
        def patched_post(url, **kwargs):
            kwargs['verify'] = False
            return original_post(url, **kwargs)
            
        curl_requests.get = patched_get
        curl_requests.post = patched_post
        
    except ImportError:
        pass


def apply_ssl_fix(emergency_bypass: bool = False):
    """
    Apply SSL configuration fixes
    
    Args:
        emergency_bypass: If True, disables SSL verification entirely (not recommended)
    """
    if emergency_bypass:
        emergency_ssl_bypass()
    else:
        configure_ssl_for_corporate_env()
        patch_yfinance_ssl()


# Auto-apply SSL fixes when module is imported
if __name__ != '__main__':
    apply_ssl_fix() 