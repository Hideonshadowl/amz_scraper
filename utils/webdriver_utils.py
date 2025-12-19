"""
WebDriver utilities for centralized Chrome browser management.

This module provides common functionality for initializing Chrome WebDriver
across different services, handling environment detection, configuration loading,
and profile management.
"""

import os
import json
import asyncio
import logging
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from typing import Optional, Dict, Any
from selenium.webdriver.common.by import By
from utils.throttle_utils import humanized_sleep

# Attempt to import undetected-chromedriver (uc) for enhanced stealth.
# If unavailable, the import will fail gracefully and standard Selenium will be used.
try:
    import undetected_chromedriver as uc  # type: ignore
    _uc_available = True
except ImportError:
    _uc_available = False

# Attempt to import selenium-wire for proxy authentication support
# If unavailable, will fall back to standard proxy handling
try:
    from seleniumwire import webdriver as seleniumwire_webdriver
    _selenium_wire_available = True
except ImportError:
    _selenium_wire_available = False

# Configure logging
logger = logging.getLogger(__name__)

# Global configuration variables
_config_cache = None
_environment_cache = None

# Standard library imports for native Chrome launching
import subprocess
import socket
import time
from pathlib import Path

# Mapping from country code to Amazon domain for login page
_AMAZON_LOGIN_DOMAINS = {
    'US': 'www.amazon.com',
    'UK': 'www.amazon.co.uk',
    'DE': 'www.amazon.de',
    'FR': 'www.amazon.fr',
    'IT': 'www.amazon.it',
    'ES': 'www.amazon.es',
    'CA': 'www.amazon.ca',
    'JP': 'www.amazon.co.jp',
    'MX': 'www.amazon.com.mx',
    'IN': 'www.amazon.in',
}

def detect_environment():
    """
    Detect if running in Docker container or locally.
    
    Returns:
        str: 'docker' if running in container, 'local' otherwise
    """
    global _environment_cache
    if _environment_cache is not None:
        return _environment_cache
    
    # Check for Docker environment indicators
    if os.path.exists('/.dockerenv'):
        _environment_cache = 'docker'
        return 'docker'
    
    if os.environ.get('DOCKER_CONTAINER') == 'true':
        _environment_cache = 'docker'
        return 'docker'
    
    # Check if running in container by looking at cgroup
    try:
        with open('/proc/1/cgroup', 'r') as f:
            if 'docker' in f.read():
                _environment_cache = 'docker'
                return 'docker'
    except:
        pass
    
    _environment_cache = 'local'
    return 'local'


def load_webdriver_config():
    """
    Load WebDriver configuration from appropriate config file.
    
    Returns:
        dict: Configuration dictionary with keys:
            - browser_profile_path: Base path for Chrome profiles
            - country_profiles: Dict mapping country codes to profile paths
            - default_country: Default country code
    """
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    
    # Choose config file based on environment
    environment = detect_environment()
    if environment == 'docker':
        config_file_path = 'server_config.docker.json'
        logger.info("Detected Docker environment, using server_config.docker.json")
    else:
        config_file_path = 'server_config.json'
        logger.info("Detected local environment, using server_config.json")
    
    # Default configuration
    config = {
        'browser_profile_path': '',
        'country_profiles': {},
        'default_country': 'US'
    }
    
    if os.path.exists(config_file_path):
        try:
            with open(config_file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                config['browser_profile_path'] = data.get('browser_profile_path', '')
                config['country_profiles'] = data.get('country_profiles', {})
                config['default_country'] = data.get('default_country', 'US')
                logger.info(f"Loaded WebDriver configuration from '{config_file_path}'")
        except json.JSONDecodeError:
            logger.error(f"Error decoding JSON from '{config_file_path}'. Using default settings.")
        except Exception as e:
            logger.error(f"Error reading '{config_file_path}': {e}. Using default settings.")
    else:
        logger.warning(f"Config file '{config_file_path}' not found. Using default settings.")
    
    _config_cache = config
    return config


def create_chrome_options(country=None, headless=None, use_uc=False):
    """
    Create Chrome options with appropriate settings for environment and country.
    
    Args:
        country (str, optional): Country code for profile selection
        headless (bool, optional): Override headless mode. If None, auto-detect based on environment
        use_uc (bool): Whether to use undetected_chromedriver options (uc.ChromeOptions)
    
    Returns:
        Options: Configured Chrome options
    """
    # Use uc.ChromeOptions for undetected_chromedriver, otherwise use standard Options
    if use_uc and _uc_available:
        options = uc.ChromeOptions()
    else:
        options = Options()
    environment = detect_environment()
    config = load_webdriver_config()
    
    # Determine headless mode
    if headless is None:
        headless = (environment == 'docker')
    
    if headless:
        options.add_argument('--headless=new')
    
    # Environment-specific options
    if environment == 'docker':
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--remote-debugging-port=9222')
        options.add_argument('--display=:99')
        logger.info("Added Docker-specific Chrome options")
    else:
        logger.info("Running in local environment - Chrome will be visible unless headless=True")
    
    # --- Stealth / anti-bot options ---
    # Note: Some options may conflict with undetected-chromedriver, so we apply them conditionally
    # 1. Remove the webdriver flag from blink features. This helps bypass basic fingerprinting checks
    #    that rely on `navigator.webdriver` or Chromium automation flags.
    options.add_argument('--disable-blink-features=AutomationControlled')
    
    # 2. Only add experimental options for regular Selenium (not undetected-chromedriver)
    # These options can conflict with undetected-chromedriver's own stealth mechanisms
    if not _uc_available or environment == 'docker':
        # Exclude the "enable-automation" switch which Chrome adds when driven by Selenium.
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        # Disable the legacy AutomationExtension.
        options.add_experimental_option('useAutomationExtension', False)
    
    # Apply country-specific Chrome profile if configured
    if country:
        country_upper = country.upper()
        profile_dir_name = config['country_profiles'].get(country_upper)
        
        if config['browser_profile_path'] and profile_dir_name:
            full_profile_path = os.path.join(config['browser_profile_path'], profile_dir_name)
            if os.path.isdir(full_profile_path):
                options.add_argument(f"user-data-dir={full_profile_path}")
                logger.info(f"Using Chrome profile for {country_upper}: {full_profile_path}")
            else:
                logger.warning(f"Profile directory not found: {full_profile_path}")
        elif config['browser_profile_path']:
            logger.warning(f"No specific profile configured for country '{country_upper}'. Using default profile.")
        else:
            logger.info("No browser_profile_path configured. Using default Chrome profile.")
    
    return options


def create_chrome_driver(country=None, headless=None, account_id=None):
    """
    Create a Chrome WebDriver instance with appropriate configuration.
    
    Args:
        country (str, optional): Country code for profile selection
        headless (bool, optional): Override headless mode. If None, auto-detect based on environment
        account_id (str, optional): Account ID for multi-account support. If None, auto-select account
    
    Returns:
        webdriver.Chrome: Configured Chrome WebDriver instance, or None if initialization failed
    """
    environment = detect_environment()
    
    # Resolve headless mode: if None, only use headless in docker environment
    # If explicitly set to True/False, respect that value
    if headless is None:
        headless = (environment == 'docker')
    
    # Determine if we should use undetected_chromedriver
    use_uc = (environment != 'docker' and _uc_available)
    
    options = create_chrome_options(country=country, headless=headless, use_uc=use_uc)
    
    config = load_webdriver_config()
    
    # Account management
    account_config = None
    selected_account_id = account_id
    
    try:
        from utils.account_manager import get_account_manager
        account_manager = get_account_manager()
        
        # Auto-select account if not specified
        if selected_account_id is None:
            selected_account_id = account_manager.get_next_account(country=country)
            if selected_account_id:
                logger.info(f"Auto-selected account: {selected_account_id}")
        
        # Get account configuration
        if selected_account_id:
            account_config = account_manager.get_account_config(selected_account_id)
            if account_config:
                logger.info(f"Using account {selected_account_id} ({account_config.get('name', 'Unknown')})")
            else:
                logger.warning(f"Account {selected_account_id} not found, falling back to legacy config")
                selected_account_id = None
        else:
            logger.info("No account selected, using legacy configuration")
            
    except Exception as e:
        logger.warning(f"Failed to initialize account manager: {e}. Using legacy configuration.")
        selected_account_id = None
        account_config = None

    # Apply account-specific proxy configuration
    proxy_config = None
    use_selenium_wire = False
    seleniumwire_options = None
    
    try:
        if account_config:
            from utils.proxy_utils import get_proxy_manager, add_proxy_to_chrome_options
            proxy_manager = get_proxy_manager()
            proxy_config = proxy_manager.get_proxy_for_account(account_config, country)
            
            if proxy_config:
                # Check if proxy needs authentication and selenium-wire is available
                if proxy_config.username and proxy_config.password and _selenium_wire_available:
                    use_selenium_wire = True
                    seleniumwire_options = {
                        "proxy": {
                            "http": f"http://{proxy_config.username}:{proxy_config.password}@{proxy_config.host}:{proxy_config.port}",
                            "https": f"http://{proxy_config.username}:{proxy_config.password}@{proxy_config.host}:{proxy_config.port}",
                            "no_proxy": "localhost,127.0.0.1"
                        }
                    }
                    logger.info(f"Using selenium-wire for authenticated proxy {proxy_config.name} for account {selected_account_id}")
                else:
                    # Fallback to standard proxy handling
                    options = add_proxy_to_chrome_options(options, proxy_config)
                    logger.info(f"Applied standard proxy {proxy_config.name} for account {selected_account_id}")
            else:
                logger.info(f"No proxy configured for account {selected_account_id}")
        else:
            # Fallback to global proxy strategy if no account config
            from utils.proxy_utils import get_proxy_for_webdriver, add_proxy_to_chrome_options
            proxy_config = get_proxy_for_webdriver(country)
            if proxy_config:
                # Check if proxy needs authentication and selenium-wire is available
                if proxy_config.username and proxy_config.password and _selenium_wire_available:
                    use_selenium_wire = True
                    seleniumwire_options = {
                        "proxy": {
                            "http": f"http://{proxy_config.username}:{proxy_config.password}@{proxy_config.host}:{proxy_config.port}",
                            "https": f"http://{proxy_config.username}:{proxy_config.password}@{proxy_config.host}:{proxy_config.port}",
                            "no_proxy": "localhost,127.0.0.1"
                        }
                    }
                    logger.info(f"Using selenium-wire for authenticated global proxy {proxy_config.name}")
                else:
                    options = add_proxy_to_chrome_options(options, proxy_config)
                    logger.info(f"Applied global proxy {proxy_config.name}")
                
    except Exception as e:
        logger.warning(f"Failed to apply proxy configuration: {e}")
        use_selenium_wire = False
        seleniumwire_options = None

    try:
        # ------------------------------------------------------------
        # 0) Use selenium-wire if proxy authentication is needed
        # ------------------------------------------------------------
        
        if use_selenium_wire:
            # Use selenium-wire for proxy authentication (highest priority)
            try:
                driver = seleniumwire_webdriver.Chrome(options=options, seleniumwire_options=seleniumwire_options)
                logger.info("Successfully created selenium-wire Chrome driver with authenticated proxy")
                
                # Apply stealth tweaks
                _apply_stealth_settings(
                    driver,
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
                    ),
                )
                
                # --- Optional Amazon auto-login ---
                try:
                    login_country = country or config.get('default_country', 'US')
                    ensure_amazon_logged_in(driver, login_country, account_config=account_config)
                except Exception as e:
                    logger.warning("ensure_amazon_logged_in failed: %s", e)
                
                # Mark account as used (if account manager is available)
                if selected_account_id:
                    try:
                        account_manager.mark_account_used(selected_account_id, f"webdriver_{int(time.time())}")
                        driver._account_id = selected_account_id
                    except Exception as e:
                        logger.warning(f"Failed to mark account {selected_account_id} as used: {e}")
                
                return driver
                
            except Exception as wire_error:
                logger.warning(f"Selenium-wire Chrome driver failed: {wire_error}")
                # Continue to other fallbacks
        
        # ------------------------------------------------------------
        # 1) Attempt native minimal-flag launch (non-Docker only, non-headless only)
        # ------------------------------------------------------------

        # Skip native launch in headless mode - native Chrome doesn't support headless
        if environment != 'docker' and not headless:
            import os
            user_data_dir = None
            profile_dir = None

            if country:
                country_upper = country.upper()
                
                # Use account-specific profile path if available
                if account_config and 'country_profiles' in account_config:
                    profile_path = account_config['country_profiles'].get(country_upper)
                    if profile_path:
                        user_data_dir = profile_path
                        logger.info(f"Using account-specific profile: {user_data_dir}")
                else:
                    # Fallback to legacy configuration
                    profile_dir_name = config['country_profiles'].get(country_upper)
                    if config['browser_profile_path'] and profile_dir_name:
                        user_data_dir = os.path.join(config['browser_profile_path'], profile_dir_name)
                        logger.info(f"Using legacy profile: {user_data_dir}")

            # Launch Chrome with minimal flags
            try:
                native_proc, debug_port = _launch_native_chrome(user_data_dir=user_data_dir)

                native_opts = Options()
                native_opts.debugger_address = f"127.0.0.1:{debug_port}"

                chrome_driver_path = get_correct_chromedriver_path()
                service = ChromeService(executable_path=chrome_driver_path)

                driver = webdriver.Chrome(service=service, options=native_opts)

                # Attach process handle for cleanup
                driver._native_proc = native_proc  # type: ignore[attr-defined]

                logger.info("WebDriver attached to existing native Chrome (port %s)", debug_port)

                # Apply stealth tweaks
                _apply_stealth_settings(
                    driver,
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
                    ),
                )

                # --- Optional Amazon auto-login ---
                try:
                    # default_country from config or provided country param
                    login_country = country or config.get('default_country', 'US')
                    ensure_amazon_logged_in(driver, login_country, account_config=account_config)
                except Exception as login_err:
                    logger.warning("Auto-login stage encountered error: %s", login_err)

                # Mark account as used (if account manager is available)
                if selected_account_id:
                    try:
                        account_manager.mark_account_used(selected_account_id, f"webdriver_{int(time.time())}")
                        # Store account ID on driver instance for later tracking
                        driver._account_id = selected_account_id
                    except Exception as e:
                        logger.warning(f"Failed to mark account {selected_account_id} as used: {e}")

                return driver

            except Exception as native_err:  # pylint: disable=broad-except
                logger.warning("Native Chrome attach failed: %s. Falling back to automation launch.", native_err)

        # ------------------------------------------------------------
        # 2) Automation fallback (uc >> Selenium)
        # ------------------------------------------------------------

        if environment != 'docker' and _uc_available:
            # Preferred: use undetected-chromedriver for local stealth.
            # Use configured browser profile path to avoid conflicts with user's regular Chrome
            
            # Check if user-data-dir is already set in options
            user_data_arg_found = False
            for arg in options.arguments:
                if arg.startswith('--user-data-dir='):
                    user_data_arg_found = True
                    logger.info(f"Using configured user data directory from options: {arg}")
                    break
            
            # If no user-data-dir is set, decide based on headless mode
            if not user_data_arg_found:
                if headless:
                    # In headless mode, always use a temporary directory to avoid profile conflicts
                    import tempfile
                    temp_user_data_dir = tempfile.mkdtemp(prefix="uc_headless_")
                    options.add_argument(f'--user-data-dir={temp_user_data_dir}')
                    logger.info(f"Headless mode: using temporary directory: {temp_user_data_dir}")
                else:
                    # Non-headless mode: use the US profile path as fallback
                    import os
                    us_profile_path = config['country_profiles'].get('US')
                    if us_profile_path:
                        # Use the exact same path as US profile
                        os.makedirs(us_profile_path, exist_ok=True)
                        options.add_argument(f'--user-data-dir={us_profile_path}')
                        logger.info(f"Using US profile path for undetected-chromedriver: {us_profile_path}")
                    else:
                        # Fallback to creating undetected_chrome subdirectory if no US profile configured
                        fallback_profile_path = config.get('browser_profile_path', '')
                        if fallback_profile_path:
                            uc_profile_path = os.path.join(fallback_profile_path, 'undetected_chrome')
                            os.makedirs(uc_profile_path, exist_ok=True)
                            options.add_argument(f'--user-data-dir={uc_profile_path}')
                            logger.info(f"No US profile configured, using undetected_chrome subdirectory: {uc_profile_path}")
                        else:
                            # Fallback to temporary directory if no config found
                            import tempfile
                            temp_user_data_dir = tempfile.mkdtemp(prefix="uc_chrome_")
                            options.add_argument(f'--user-data-dir={temp_user_data_dir}')
                            logger.info(f"No configured profile found, using temporary directory: {temp_user_data_dir}")
            
            # Try to create undetected Chrome driver with SSL error handling
            # Note: headless mode is set via options.add_argument('--headless=new'), not via uc.Chrome(headless=True)
            # Setting both can cause conflicts in some uc versions
            try:
                driver = uc.Chrome(options=options, use_subprocess=False)
                logger.info(f"WebDriver initialized successfully using undetected-chromedriver (headless={headless})")
            except Exception as uc_error:
                # If SSL certificate error occurs, try to use bypass or fallback
                if "SSL: CERTIFICATE_VERIFY_FAILED" in str(uc_error) or "certificate verify failed" in str(uc_error):
                    logger.warning("SSL certificate verification failed for undetected-chromedriver, attempting SSL bypass")
                    
                    # Try to configure SSL context to bypass certificate verification
                    try:
                        import ssl
                        import urllib.request
                        
                        # Create SSL context that doesn't verify certificates
                        ssl_context = ssl.create_default_context()
                        ssl_context.check_hostname = False
                        ssl_context.verify_mode = ssl.CERT_NONE
                        
                        # Install the SSL context globally for urllib
                        urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl_context)))
                        
                        # Try again with SSL bypass
                        driver = uc.Chrome(options=options, use_subprocess=False)
                        logger.info("Successfully created undetected-chromedriver with SSL bypass")
                    except Exception as retry_error:
                        logger.warning(f"Undetected-chromedriver still failed after SSL bypass: {retry_error}")
                        # Fall back to regular ChromeDriver
                        logger.info("Falling back to regular ChromeDriver due to undetected-chromedriver SSL issues")
                        try:
                            chrome_driver_path = get_correct_chromedriver_path()
                            service = ChromeService(executable_path=chrome_driver_path)
                            driver = webdriver.Chrome(service=service, options=options)
                            logger.info(f"WebDriver initialized successfully with regular ChromeDriver: {chrome_driver_path}")
                        except Exception as fallback_error:
                            logger.error(f"Regular ChromeDriver fallback also failed: {fallback_error}")
                            # Final fallback
                            service = ChromeService()
                            driver = webdriver.Chrome(service=service, options=options)
                            logger.info("WebDriver initialized successfully (final fallback)")
                else:
                    # For other errors, just re-raise
                    raise uc_error
            
            # Store temp directory for cleanup if it was created
            if 'temp_user_data_dir' in locals():
                driver._temp_user_data_dir = temp_user_data_dir
            
            # Store proxy extension directories for cleanup if they exist
            if hasattr(options, '_proxy_extension_dirs'):
                driver._proxy_extension_dirs = options._proxy_extension_dirs
                
        else:
            # Fallback when uc is not available or in Docker environment
            if environment == 'docker':
                # In Docker, use the system chromium/chrome
                service = ChromeService()
                driver = webdriver.Chrome(service=service, options=options)
                logger.info("WebDriver initialized successfully in Docker environment")
            else:
                # Local fallback: vanilla Selenium ChromeDriver
                try:
                    chrome_driver_path = get_correct_chromedriver_path()
                    service = ChromeService(executable_path=chrome_driver_path)
                    driver = webdriver.Chrome(service=service, options=options)
                    logger.info(
                        "WebDriver initialized successfully in local environment with driver: %s",
                        chrome_driver_path,
                    )
                except Exception as wd_manager_error:
                    logger.error("ChromeDriverManager failed: %s", wd_manager_error)
                    # Final fallback
                    service = ChromeService()
                    driver = webdriver.Chrome(service=service, options=options)
                    logger.info("WebDriver initialized successfully (fallback)")
        
        # Apply additional JS / CDP stealth tweaks even if uc is used
        # Skip in headless mode as it can cause issues with temporary profiles
        if not headless:
            _apply_stealth_settings(
                driver,
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
                ),
            )
            
            # --- Optional Amazon auto-login ---
            try:
                # default_country from config or provided country param
                login_country = country or config.get('default_country', 'US')
                ensure_amazon_logged_in(driver, login_country, account_config=account_config)
            except Exception as e:
                logger.warning("ensure_amazon_logged_in failed: %s", e)
        else:
            logger.info("Headless mode: skipping stealth settings and auto-login")
        
        # Mark account as used (if account manager is available)
        if selected_account_id:
            try:
                account_manager.mark_account_used(selected_account_id, f"webdriver_{int(time.time())}")
                # Store account ID on driver instance for later tracking
                driver._account_id = selected_account_id
            except Exception as e:
                logger.warning(f"Failed to mark account {selected_account_id} as used: {e}")
        
        return driver
    
    except Exception as e:
        logger.error(f"Failed to initialize WebDriver: {e}", exc_info=True)
        return None


# ---------------------------------------------------------------------------
# Deprecated / Compatibility: async wrapper removed per single-thread requirement
# ---------------------------------------------------------------------------

async def create_chrome_driver_async(*args, **kwargs):
    """[DEPRECATED] Async driver creation is disabled.

    This thin wrapper exists only for backward compatibility with legacy
    `await create_chrome_driver_async(...)` call sites.  It logs a warning and
    immediately delegates to the synchronous :func:`create_chrome_driver` so
    that the whole scraping flow remains **single-threaded / single-profile**.
    """
    logger.warning("create_chrome_driver_async is deprecated – falling back to synchronous create_chrome_driver().")
    # Simply call the sync version to ensure a single browser instance.
    return create_chrome_driver(*args, **kwargs)


def get_country_domains():
    """
    Get the mapping of country codes to Amazon domains.
    
    Returns:
        dict: Mapping of country codes to Amazon domain names
    """
    return {
        'US': 'www.amazon.com',
        'UK': 'www.amazon.co.uk',
        'DE': 'www.amazon.de',
        'FR': 'www.amazon.fr',
        'IT': 'www.amazon.it',
        'ES': 'www.amazon.es'
    }


def validate_country(country):
    """
    Validate and normalize country code.
    
    Args:
        country (str): Country code to validate
    
    Returns:
        str: Normalized country code, or default country if invalid
    """
    config = load_webdriver_config()
    country_domains = get_country_domains()
    
    if country and country.upper() in country_domains:
        return country.upper()
    else:
        logger.warning(f"Unsupported country: {country}. Using default: {config['default_country']}")
        return config['default_country']


# Convenience functions for backward compatibility
def get_browser_profile_path():
    """Get the browser profile path from configuration."""
    config = load_webdriver_config()
    return config['browser_profile_path']


def get_country_profiles():
    """Get the country profiles mapping from configuration."""
    config = load_webdriver_config()
    return config['country_profiles']


def get_default_country():
    """Get the default country from configuration."""
    config = load_webdriver_config()
    return config['default_country']


def cleanup_webdriver(driver):
    """
    Safely cleanup a WebDriver instance.
    
    Args:
        driver: WebDriver instance to cleanup
    """
    if driver:
        try:
            # Close all windows
            driver.quit()

            # If we launched a native Chrome process, terminate it explicitly
            native_proc = getattr(driver, "_native_proc", None)
            if native_proc and native_proc.poll() is None:
                native_proc.terminate()
                logger.info("Native Chrome process terminated")

            # Clean up temporary user data directory if it exists
            temp_user_data_dir = getattr(driver, "_temp_user_data_dir", None)
            if temp_user_data_dir and os.path.exists(temp_user_data_dir):
                try:
                    import shutil
                    shutil.rmtree(temp_user_data_dir)
                    logger.info(f"Cleaned up temporary user data directory: {temp_user_data_dir}")
                except Exception as cleanup_error:
                    logger.warning(f"Failed to cleanup temporary directory {temp_user_data_dir}: {cleanup_error}")

            # Clean up proxy extension directories if they exist
            proxy_extension_dirs = getattr(driver, "_proxy_extension_dirs", None)
            if proxy_extension_dirs:
                for extension_dir in proxy_extension_dirs:
                    if os.path.exists(extension_dir):
                        try:
                            import shutil
                            shutil.rmtree(extension_dir)
                            logger.info(f"Cleaned up proxy extension directory: {extension_dir}")
                        except Exception as cleanup_error:
                            logger.warning(f"Failed to cleanup proxy extension directory {extension_dir}: {cleanup_error}")

            logger.info("WebDriver cleaned up successfully")
        except Exception as e:
            logger.warning(f"Error during WebDriver cleanup: {e}")
            try:
                # Force kill if quit() doesn't work
                if hasattr(driver, 'service') and hasattr(driver.service, 'process'):
                    if driver.service.process:
                        driver.service.process.terminate()
                        logger.info("WebDriver service process terminated")
            except Exception as cleanup_error:
                logger.error(f"Failed to force cleanup WebDriver: {cleanup_error}")


def kill_existing_chrome_processes():
    """
    Kill any existing ChromeDriver processes that might be hanging.
    This is useful for cleanup before starting new WebDriver instances.
    Note: This only kills ChromeDriver processes, not regular Chrome browsers.
    """
    import subprocess
    import platform
    
    try:
        system = platform.system().lower()
        
        if system == 'darwin':  # macOS
            # Only kill ChromeDriver processes, not regular Chrome browsers
            result = subprocess.run(['pkill', '-f', 'chromedriver'], capture_output=True)
            if result.returncode == 0:
                logger.info("Killed existing ChromeDriver processes on macOS")
            else:
                logger.info("No ChromeDriver processes found to kill on macOS")
        elif system == 'linux':
            # Only kill ChromeDriver processes
            result = subprocess.run(['pkill', '-f', 'chromedriver'], capture_output=True)
            if result.returncode == 0:
                logger.info("Killed existing ChromeDriver processes on Linux")
            else:
                logger.info("No ChromeDriver processes found to kill on Linux")
        elif system == 'windows':
            # Only kill ChromeDriver processes
            result = subprocess.run(['taskkill', '/F', '/IM', 'chromedriver.exe'], capture_output=True)
            if result.returncode == 0:
                logger.info("Killed existing ChromeDriver processes on Windows")
            else:
                logger.info("No ChromeDriver processes found to kill on Windows")
            
    except Exception as e:
        logger.warning(f"Could not kill existing ChromeDriver processes: {e}")


# ---------------------------------------------------------------------------
# Stealth helpers
# ---------------------------------------------------------------------------


def _apply_stealth_settings(driver, user_agent: Optional[str] = None, extra_headers: Optional[dict] = None):
    """Apply common anti-bot / stealth settings to the given WebDriver instance.

    This performs three key actions:
    1. Overrides the `navigator.webdriver` property to `undefined`.
    2. Optionally overrides the User-Agent string and platform via Chrome DevTools Protocol.
    3. Optionally sets extra HTTP headers (e.g., sec-ch-ua, accept-language) via CDP.

    Args:
        driver: The Selenium ``webdriver.Chrome`` instance.
        user_agent: Optional custom user-agent string to present to the target site.
        extra_headers: Optional mapping of additional HTTP headers to inject on every request.
    """

    try:
        # 1. Hide Selenium by removing navigator.webdriver
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        # 2. Override UA if requested
        if user_agent:
            driver.execute_cdp_cmd(
                "Network.setUserAgentOverride",
                {
                    "userAgent": user_agent,
                    # Most basic fingerprinting checks also inspect platform.
                    # macOS is used here as a sensible default and can be changed by caller.
                    "platform": "macOS",
                },
            )
            # Network domain must be enabled before manipulating headers.
            driver.execute_cdp_cmd("Network.enable", {})

        # 3. Extra HTTP headers
        if extra_headers:
            # Ensure Network domain is enabled.
            driver.execute_cdp_cmd("Network.enable", {})
            driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {"headers": extra_headers})

    except Exception as e:  # pylint: disable=broad-except
        # These operations are best-effort; failure should not crash workflow.
        logger.warning(f"Failed to apply stealth settings: {e}")


# ---------------------------------------------------------------------------
# Native Chrome helpers
# ---------------------------------------------------------------------------


def _find_chrome_executable() -> Optional[str]:
    """Best-effort discovery of the Chrome/Chromium executable on common platforms."""
    potential_paths = [
        # macOS default
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        # macOS ARM (same path normally)
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        # Linux typical locations
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ]

    # Windows specific paths
    if os.name == "nt":
        potential_paths += [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.join(os.getenv("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
        ]
        # Try 'where chrome' command to find Chrome in PATH
        try:
            import subprocess
            result = subprocess.run(["where", "chrome"], capture_output=True, text=True, shell=True)
            if result.returncode == 0:
                for p in result.stdout.strip().splitlines():
                    if Path(p.strip()).exists():
                        return p.strip()
        except Exception:
            pass

    for p in potential_paths:
        if Path(p).exists():
            return p

    # Check environment variable override
    env_path = os.getenv("CHROME_EXECUTABLE")
    if env_path and Path(env_path).exists():
        return env_path

    # Fallback: rely on shutil.which
    import shutil

    for bin_name in ["google-chrome", "chromium-browser", "chromium", "chrome"]:
        chrome_bin = shutil.which(bin_name)
        if chrome_bin:
            return chrome_bin
    return None


def _get_free_port() -> int:
    """Get an available localhost TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def get_correct_chromedriver_path():
    """获取正确的ChromeDriver路径，处理ARM64 Mac的路径问题"""
    import os
    import stat
    
    try:
        # 使用ChromeDriverManager获取基础路径
        base_path = ChromeDriverManager().install()
        logger.debug(f"ChromeDriverManager returned: {base_path}")
        
        # 检查路径是否正确（不是文档文件）
        if os.path.isfile(base_path) and os.access(base_path, os.X_OK):
            # 额外检查：确保不是文档文件
            if not base_path.endswith('.chromedriver') and 'THIRD_PARTY_NOTICES' not in base_path:
                logger.info(f"Using valid ChromeDriver path: {base_path}")
                return base_path
        
        # 如果路径不正确，在同一目录中查找真正的chromedriver
        if base_path and os.path.exists(base_path):
            parent_dir = os.path.dirname(base_path)
            logger.debug(f"Searching for correct chromedriver in: {parent_dir}")
            
            # 搜索实际的chromedriver可执行文件
            for root, dirs, files in os.walk(parent_dir):
                for filename in files:
                    # Check for both chromedriver and chromedriver.exe
                    if filename == "chromedriver" or filename == "chromedriver.exe":
                        candidate_path = os.path.join(root, filename)
                        if os.path.isfile(candidate_path):
                            try:
                                # For Windows, check for .exe extension
                                if os.name == 'nt' and filename == "chromedriver.exe":
                                    logger.info(f"Found correct ChromeDriver for Windows: {candidate_path}")
                                    return candidate_path
                                
                                # For Mac/Linux, check if it's a binary file
                                if os.name != 'nt' and filename == "chromedriver":
                                    with open(candidate_path, 'rb') as f:
                                        header = f.read(4)
                                        if len(header) >= 4:
                                            # 检查是否为可执行文件（Mac: Mach-O, Linux: ELF）
                                            if (header.startswith(b'\xfe\xed\xfa') or 
                                                header.startswith(b'\xcf\xfa\xed\xfe') or
                                                header.startswith(b'\x7fELF')):
                                                
                                                # 添加执行权限
                                                if not os.access(candidate_path, os.X_OK):
                                                    file_stat = os.stat(candidate_path)
                                                    os.chmod(candidate_path, file_stat.st_mode | stat.S_IEXEC)
                                                    logger.info(f"Added execute permission to: {candidate_path}")
                                                
                                                logger.info(f"Found correct ChromeDriver: {candidate_path}")
                                                return candidate_path
                            except Exception as e:
                                logger.debug(f"Error checking file {candidate_path}: {e}")
                                continue
        
        # 如果还是找不到，返回原路径让Selenium处理错误
        logger.warning(f"Could not find valid chromedriver, returning original path: {base_path}")
        return base_path
        
    except Exception as e:
        logger.error(f"Error getting ChromeDriver path: {e}")
        
        # 最后的备选方案：尝试系统chromedriver
        import shutil
        system_chromedriver = shutil.which("chromedriver")
        if system_chromedriver:
            logger.info(f"Using system ChromeDriver as fallback: {system_chromedriver}")
            return system_chromedriver
        
        raise RuntimeError(f"Could not locate ChromeDriver executable: {e}")


def _launch_native_chrome(user_data_dir: Optional[str] = None, profile_dir: Optional[str] = None) -> tuple[subprocess.Popen, int]:
    """Launch a *regular* Chrome process with minimal flags and remote-debugging enabled.

    Returns (process, remote_debugging_port).
    Raises RuntimeError if Chrome binary not found or launch failed.
    """

    chrome_exec = _find_chrome_executable()
    if not chrome_exec:
        raise RuntimeError("Chrome executable not found on this system; cannot launch native browser.")

    port = _get_free_port()

    cmd = [
        chrome_exec,
        f"--remote-debugging-port={port}",
    ]

    # Maintain user profile so that login cookies persist
    if user_data_dir:
        cmd.append(f"--user-data-dir={user_data_dir}")
    if profile_dir:
        cmd.append(f"--profile-directory={profile_dir}")

    # Keep command line minimal like real user launch
    cmd.extend(["--flag-switches-begin", "--flag-switches-end"])

    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)

    # Wait until DevTools endpoint becomes available (max 10 secs)
    deadline = time.time() + 30
    import urllib.request

    endpoint = f"http://127.0.0.1:{port}/json/version"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(endpoint, timeout=1):
                break
        except Exception:
            time.sleep(0.25)
    else:
        proc.kill()
        raise RuntimeError("Timed out waiting for Chrome DevTools endpoint to become available")

    return proc, port


def _get_login_credentials(account_config=None):
    """Return (email, password) from account config, env vars or default hard-coded values.
    
    Args:
        account_config: Account configuration dictionary. If provided, uses login credentials from this config.
    
    Returns:
        tuple: (email, password) for Amazon login
    """
    # First priority: account-specific credentials
    if account_config and 'login' in account_config:
        login_info = account_config['login']
        email = login_info.get('email')
        password = login_info.get('password')
        if email and password:
            logger.debug(f"Using account-specific credentials for {email}")
            return email, password
    
    # Second priority: environment variables
    email = os.getenv('AMAZON_EMAIL')
    password = os.getenv('AMAZON_PASSWORD')
    if email and password:
        logger.debug(f"Using environment credentials for {email}")
        return email, password
    
    # Third priority: config file (legacy)
    try:
        config = load_webdriver_config()
        amazon_login = config.get('amazon_login', {})
        email = amazon_login.get('email')
        password = amazon_login.get('password')
        if email and password:
            logger.debug(f"Using config file credentials for {email}")
            return email, password
    except Exception as e:
        logger.warning(f"Failed to load credentials from config: {e}")
    
    # Final fallback: default hard-coded values (for development)
    logger.warning("Using default fallback credentials")
    return 'victor.cogent@gmail.com', 'AAaa!!22'


def mark_account_task_completed(account_id, task_id, success=True, response_time=None, error_message=None):
    """Mark a task as completed for account tracking.
    
    Args:
        account_id: Account ID used for the task
        task_id: Unique task identifier
        success: Whether the task was successful
        response_time: Task execution time in seconds
        error_message: Error message if task failed
    """
    if not account_id:
        return
        
    try:
        from utils.account_manager import get_account_manager
        account_manager = get_account_manager()
        account_manager.mark_task_completed(
            account_id=account_id,
            task_id=task_id,
            success=success,
            response_time=response_time,
            error_message=error_message
        )
    except Exception as e:
        logger.warning(f"Failed to mark task completion for account {account_id}: {e}")


def get_account_from_driver(driver):
    """Extract account ID from driver instance if available.
    
    Args:
        driver: WebDriver instance
        
    Returns:
        str or None: Account ID if available
    """
    try:
        return getattr(driver, '_account_id', None)
    except:
        return None


def _is_signed_in(driver):
    """Heuristically determine if the current browser session is already signed in."""
    try:
        # The nav account element shows 'Hello, Sign in' when NOT logged
        account_span = driver.find_element(By.ID, 'nav-link-accountList-nav-line-1')
        text = account_span.text.strip().lower()
        if 'sign in' in text or 'signin' in text or 'hello' in text and 'sign in' in text:
            return False
        return True
    except Exception:
        # Fallback to URL check
        return not ('/ap/signin' in driver.current_url)


def _amazon_login(driver, country='US', account_config=None):
    """Attempt to log in to Amazon using stored credentials.
    Returns True on (assumed) success, False otherwise.
    
    Args:
        driver: WebDriver instance
        country: Country code
        account_config: Account configuration for multi-account support
    """
    email, password = _get_login_credentials(account_config=account_config)
    domain = _AMAZON_LOGIN_DOMAINS.get(country.upper(), 'www.amazon.com')
    login_url = f"https://{domain}/ap/signin"

    try:
        driver.get(login_url)
        humanized_sleep(base=2)

        # Step 1: Enter email
        email_input = driver.find_element(By.ID, 'ap_email')
        email_input.clear()
        email_input.send_keys(email)
        continue_btn = driver.find_element(By.ID, 'continue')
        continue_btn.click()
        humanized_sleep(base=1.5)

        # Step 2: Enter password
        password_input = driver.find_element(By.ID, 'ap_password')
        password_input.clear()
        password_input.send_keys(password)
        sign_in_btn = driver.find_element(By.ID, 'signInSubmit')
        sign_in_btn.click()
        humanized_sleep(base=3)

        # Skip 2FA or other optional screens if they appear
        # We simply continue if not present
        return _is_signed_in(driver)
    except Exception as e:
        logger.warning("Amazon login attempt failed: %s", e)
        return False


def ensure_amazon_logged_in(driver, country='US', account_config=None):
    """Ensure the driver has an authenticated Amazon session.
    This is safe to call multiple times.
    
    Args:
        driver: WebDriver instance
        country: Country code for Amazon domain
        account_config: Account configuration for multi-account support
    """
    try:
        # 1) Navigate to country-specific Amazon homepage
        domain = _AMAZON_LOGIN_DOMAINS.get(country.upper(), 'www.amazon.com')
        homepage = f"https://{domain}/"
        try:
            driver.get(homepage)
            humanized_sleep(base=2)
        except Exception as nav_err:
            logger.debug("Could not navigate to Amazon homepage %s: %s", homepage, nav_err)

        # 2) Determine whether already signed in
        if _is_signed_in(driver):
            return True

        # 3) Perform login flow if needed
        return _amazon_login(driver, country, account_config=account_config)
    except Exception as e:
        logger.warning("ensure_amazon_logged_in failed: %s", e)
        return False 