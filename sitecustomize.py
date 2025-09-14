import os
import certifi
import ssl
import urllib3


def _ensure_ca_bundle() -> None:
	"""Configure SSL certificates for all HTTP libraries"""
	ca_path = certifi.where()
	
	# Set environment variables for various SSL libraries
	os.environ.setdefault('SSL_CERT_FILE', ca_path)
	os.environ.setdefault('REQUESTS_CA_BUNDLE', ca_path)
	os.environ.setdefault('CURL_CA_BUNDLE', ca_path)
	
	# For Windows environments behind corporate proxies
	try:
		# Try to use Windows certificate store if available
		import pip_system_certs.wrapt_requests
	except ImportError:
		pass
	
	# Configure urllib3 to use the CA bundle
	try:
		urllib3.util.ssl_.DEFAULT_CIPHERS += ':HIGH:!DH:!aNULL'
		urllib3.util.ssl_.DEFAULT_CIPHERS += ':ECDH+AESGCM:DH+AESGCM:ECDH+AES256:DH+AES256'
	except AttributeError:
		pass
	
	# Disable SSL warnings for corporate environments (optional)
	if os.getenv('DISABLE_SSL_WARNINGS', '').lower() in ('1', 'true', 'yes'):
		urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _configure_yfinance_ssl():
	"""Configure yfinance to handle SSL properly"""
	try:
		import yfinance as yf
		# Set default session with proper SSL configuration
		import requests
		session = requests.Session()
		session.verify = certifi.where()
		# Apply to yfinance's default session if possible
		if hasattr(yf.utils, '_get_session'):
			yf.utils._get_session = lambda: session
	except ImportError:
		pass


_ensure_ca_bundle()
_configure_yfinance_ssl() 