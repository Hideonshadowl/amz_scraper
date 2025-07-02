import logging
import time
from typing import Tuple, Optional
from selenium.webdriver.common.by import By
from utils.notification_utils import send_feishu_notification

logger = logging.getLogger(__name__)


def _attempt_continue_shopping_click(driver):
    """Attempt to click the 'Continue shopping' button if present."""
    button_selectors = [
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'continue shopping')]",
        "//button[contains(translate(@alt,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'continue shopping')]",
        "//input[contains(translate(@value,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'continue shopping')]",
        "//*[contains(@class,'a-button-text') and contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'continue shopping')]",
    ]
    for selector in button_selectors:
        try:
            elements = driver.find_elements(By.XPATH, selector)
            for btn in elements:
                if btn.is_displayed() and btn.is_enabled():
                    try:
                        btn.click()
                    except Exception:
                        driver.execute_script("arguments[0].click();", btn)
                    logger.info("Clicked 'Continue shopping' button via selector: %s", selector)
                    time.sleep(2)
                    return True
        except Exception:
            continue
    return False


def check_login_captcha_issues(
    driver,
    country: str,
    identifier: Optional[str] = None,
) -> Tuple[bool, Optional[str], Optional[str]]:
    """Common checker for login / CAPTCHA / access issues on Amazon pages.

    Parameters
    ----------
    driver : WebDriver
        Active Selenium WebDriver instance.
    country : str
        Marketplace country code (e.g. "US", "UK").
    identifier : str, optional
        Context identifier (e.g. ASIN, BSR category id) to ease troubleshooting.

    Returns
    -------
    has_issue : bool
    issue_type : str or None
        One of {"captcha", "access_issue", "continue_shopping"}.
    issue_message : str or None
    """
    page_source = driver.page_source.lower()
    current_url = driver.current_url

    # 1. CAPTCHA check
    captcha_indicators = {
        "robot check": "robot check",
        "type the characters you see in this image": "image characters",
        "enter the characters you see below": "characters below",
        "bot check": "bot check",
        "verify your identity": "verify identity",
    }
    for phrase, indicator in captcha_indicators.items():
        if phrase in page_source:
            return _handle_issue(
                issue_type="captcha",
                indicator=indicator,
                country=country,
                identifier=identifier,
                current_url=current_url,
            )

    # 2. Continue-shopping interstitial (special case, we will attempt auto-click)
    if "click the button below to continue shopping" in page_source:
        clicked = _attempt_continue_shopping_click(driver)
        action_desc = "(auto-clicked)" if clicked else "(auto-click failed)"
        return _handle_issue(
            issue_type="continue_shopping",
            indicator="continue shopping",
            country=country,
            identifier=identifier,
            current_url=current_url,
            extra_info=action_desc,
        )

    # 3. Access-issue checks
    access_issue_indicators = {
        "sorry, we just need to make sure you're not a robot": "robot apology",
        "unusual activity": "unusual activity",
        "we've detected unusual activity": "detected unusual",
        "access denied": "access denied",
    }
    for phrase, indicator in access_issue_indicators.items():
        if phrase in page_source:
            return _handle_issue(
                issue_type="access_issue",
                indicator=indicator,
                country=country,
                identifier=identifier,
                current_url=current_url,
            )

    # No issue detected
    return False, None, None


def _handle_issue(
    *,
    issue_type: str,
    indicator: str,
    country: str,
    identifier: Optional[str],
    current_url: str,
    extra_info: str = "",
):
    ctx = f" Identifier: {identifier}" if identifier else ""
    message = (
        f"[{issue_type.upper()}] Indicator: '{indicator}'.{ctx} Country: {country}.\nURL: {current_url} {extra_info}"
    )
    send_feishu_notification(message)
    logger.warning(message)
    return True, issue_type, message 