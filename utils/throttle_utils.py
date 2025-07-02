import time
import random
import asyncio
import json
import os
import logging
from typing import Tuple, Optional

# Attempt to reuse environment-detection logic from webdriver_utils without importing heavy Selenium deps.
try:
    from utils.webdriver_utils import detect_environment  # pylint: disable=import-error
except Exception:
    def detect_environment() -> str:  # fallback stub for safety
        if os.path.exists('/.dockerenv') or os.environ.get('DOCKER_CONTAINER') == 'true':
            return 'docker'
        return 'local'

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
_config_cache: Optional[dict] = None


def _load_throttle_config() -> dict:
    """Load the scraper_throttle section from server_config* files.

    Returns a dictionary with keys:
        * base_delay (float)
        * jitter (Tuple[float, float])
    If the config section or file is missing, sensible defaults are returned.
    """
    global _config_cache  # noqa: PLW0603
    if _config_cache is not None:
        return _config_cache

    # Determine which config file to read (reuse environment detection).
    env = detect_environment()
    config_file = 'server_config.docker.json' if env == 'docker' else 'server_config.json'

    # Defaults (≈ 30 % slower than original 1-second sleeps → base 1.3).
    cfg = {
        'base_delay': 1.3,
        'jitter': (0.8, 1.4),
    }

    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as fp:
                raw = json.load(fp) or {}
            throttle_section = raw.get('scraper_throttle', {})
            if isinstance(throttle_section, dict):
                cfg['base_delay'] = float(throttle_section.get('base_delay', cfg['base_delay']))
                jitter = throttle_section.get('jitter') or cfg['jitter']
                if isinstance(jitter, (list, tuple)) and len(jitter) == 2:
                    cfg['jitter'] = (float(jitter[0]), float(jitter[1]))
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Failed to load scraper_throttle configuration from %s – using defaults (%s). Error: %s", config_file, cfg, exc)

    _config_cache = cfg
    return cfg


def _calc_sleep_duration(base: float, jitter: Tuple[float, float]) -> float:
    """Compute actual sleep duration applying jitter multiplier."""
    low, high = jitter
    return base * random.uniform(low, high)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def humanized_sleep(base: Optional[float] = None, jitter: Optional[Tuple[float, float]] = None) -> float:
    """Blocking sleep with human-like randomness.

    Args:
        base: base seconds before jitter multiplier. If None, uses config base_delay.
        jitter: (min, max) multiplier. If None, uses config jitter.

    Returns:
        The actual seconds slept (float).
    """
    cfg = _load_throttle_config()
    base = base if base is not None else cfg['base_delay']
    jitter = jitter if jitter is not None else cfg['jitter']

    duration = _calc_sleep_duration(base, jitter) if base > 0 else 0.0
    if duration > 0:
        time.sleep(duration)
    return duration


async def async_humanized_sleep(base: Optional[float] = None, jitter: Optional[Tuple[float, float]] = None) -> float:
    """Async version of humanized_sleep.

    Returns actual sleep time.
    """
    cfg = _load_throttle_config()
    base = base if base is not None else cfg['base_delay']
    jitter = jitter if jitter is not None else cfg['jitter']

    duration = _calc_sleep_duration(base, jitter) if base > 0 else 0.0
    if duration > 0:
        await asyncio.sleep(duration)
    return duration


# Convenience alias for backwards compatibility: allow importing as sleep utils.
__all__ = [
    'humanized_sleep',
    'async_humanized_sleep',
] 