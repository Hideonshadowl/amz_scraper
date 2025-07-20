import os
import json
import time
import gzip
import shutil
import tarfile
from datetime import datetime, timedelta
from pathlib import Path
import re
from bs4 import BeautifulSoup, Comment
from typing import Optional, Dict, Any

from utils.logging_utils import get_logger

logger = get_logger(__name__)

class HtmlBackupManager:
    """
    Manager class for HTML backup operations including cleaning, storage, and compression.
    """
    
    def __init__(self, config_path: str = 'config/server_config.json'):
        """
        Initialize the HTML backup manager with configuration.
        
        Args:
            config_path: Path to the server configuration file
        """
        self.config = self._load_config(config_path)
        self.backup_enabled = self.config.get('html_backup', {}).get('enabled', False)
        self.backup_path = self.config.get('html_backup', {}).get('local_backup_path', './data/backup')
        self.remove_scripts_styles = self.config.get('html_backup', {}).get('remove_scripts_and_styles', True)
        self.categories = self.config.get('html_backup', {}).get('categories', {})
        
        if self.backup_enabled:
            self._ensure_backup_directory()
            logger.info(f"HTML backup manager initialized. Backup path: {self.backup_path}")
        else:
            logger.info("HTML backup is disabled in configuration")
    
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from JSON file."""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {config_path} not found. Using default settings.")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing config file {config_path}: {e}")
            return {}
    
    def _ensure_backup_directory(self):
        """Ensure the backup directory structure exists."""
        try:
            Path(self.backup_path).mkdir(parents=True, exist_ok=True)
            logger.debug(f"Backup directory ensured: {self.backup_path}")
        except Exception as e:
            logger.error(f"Failed to create backup directory {self.backup_path}: {e}")
    
    def _clean_html(self, html_content: str) -> str:
        """
        Clean HTML by removing JavaScript, CSS, and other unnecessary elements.
        
        Args:
            html_content: Raw HTML content
            
        Returns:
            Cleaned HTML content
        """
        if not self.remove_scripts_styles:
            return html_content
        
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove script tags
            for script in soup.find_all('script'):
                script.decompose()
            
            # Remove style tags
            for style in soup.find_all('style'):
                style.decompose()
            
            # Remove link tags for stylesheets
            for link in soup.find_all('link', rel='stylesheet'):
                link.decompose()
            
            # Remove comments
            for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
                comment.extract()
            
            # Remove inline styles
            for tag in soup.find_all(style=True):
                del tag['style']
            
            # Remove JavaScript event handlers
            js_attributes = ['onclick', 'onload', 'onmouseover', 'onmouseout', 
                           'onchange', 'onsubmit', 'onkeydown', 'onkeyup', 'onfocus', 'onblur']
            for attr in js_attributes:
                for tag in soup.find_all(attrs={attr: True}):
                    del tag[attr]
            
            cleaned_html = str(soup)
            logger.debug("HTML content cleaned successfully")
            return cleaned_html
            
        except Exception as e:
            logger.error(f"Error cleaning HTML: {e}")
            return html_content  # Return original if cleaning fails
    
    def _generate_filename(self, identifier: str, category: str, additional_info: Dict = None) -> str:
        """
        Generate filename for HTML backup.
        
        Args:
            identifier: Main identifier (e.g., ASIN, search keywords)
            category: Category type (asin, search, bsr)
            additional_info: Additional information to include in filename
            
        Returns:
            Generated filename
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Clean identifier for filename (remove special characters)
        clean_identifier = re.sub(r'[^\w\-_]', '_', str(identifier))
        
        # Base filename
        filename = f"{clean_identifier}_{timestamp}"
        
        # Add additional info if provided
        if additional_info:
            for key, value in additional_info.items():
                if value:
                    clean_value = re.sub(r'[^\w\-_]', '_', str(value))
                    filename += f"_{key}_{clean_value}"
        
        return f"{filename}.html"
    
    def _get_daily_backup_path(self, category: str) -> Path:
        """
        Get the backup path for today's date and category.
        
        Args:
            category: Category type (asin, search, bsr)
            
        Returns:
            Path object for the backup directory
        """
        today = datetime.now().strftime('%Y-%m-%d')
        category_name = self.categories.get(category, category)
        daily_path = Path(self.backup_path) / today / category_name
        daily_path.mkdir(parents=True, exist_ok=True)
        return daily_path
    
    def save_html_backup(self, html_content: str, identifier: str, category: str, 
                        additional_info: Dict = None) -> Optional[str]:
        """
        Save HTML content as backup file.
        
        Args:
            html_content: Raw HTML content to save
            identifier: Main identifier (e.g., ASIN, search keywords)
            category: Category type (asin, search, bsr)
            additional_info: Additional information to include in filename
            
        Returns:
            Path to saved file or None if failed
        """
        if not self.backup_enabled:
            return None
        
        try:
            # Clean HTML content
            cleaned_html = self._clean_html(html_content)
            
            # Generate filename and path
            filename = self._generate_filename(identifier, category, additional_info)
            daily_path = self._get_daily_backup_path(category)
            file_path = daily_path / filename
            
            # Save to file
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(cleaned_html)
            
            logger.info(f"HTML backup saved: {file_path}")
            return str(file_path)
            
        except Exception as e:
            logger.error(f"Failed to save HTML backup for {identifier}: {e}")
            return None
    
    def compress_old_backups(self, days_old: int = 7, include_today: bool = False) -> list:
        """
        Compress backup files older than specified days.
        
        Args:
            days_old: Number of days old to consider for compression
            include_today: Whether to include today's backup in compression
            
        Returns:
            List of created compressed files
        """
        if not self.backup_enabled:
            return []
        
        compressed_files = []
        cutoff_date = datetime.now() - timedelta(days=days_old)
        today_date = datetime.now().date()
        backup_root = Path(self.backup_path)
        
        try:
            for date_dir in backup_root.iterdir():
                if not date_dir.is_dir():
                    continue
                
                try:
                    dir_date = datetime.strptime(date_dir.name, '%Y-%m-%d')
                    dir_date_only = dir_date.date()
                    
                    # Check if directory should be compressed
                    should_compress = False
                    if include_today and dir_date_only == today_date:
                        should_compress = True
                        logger.info(f"Including today's backup for compression: {date_dir.name}")
                    elif dir_date < cutoff_date:
                        should_compress = True
                        logger.info(f"Including old backup for compression: {date_dir.name}")
                    
                    if should_compress:
                        # Create compressed archive
                        archive_name = f"{date_dir.name}_backup.tar.gz"
                        archive_path = backup_root / archive_name
                        
                        with tarfile.open(archive_path, 'w:gz') as tar:
                            tar.add(date_dir, arcname=date_dir.name)
                        
                        # Remove original directory after successful compression
                        shutil.rmtree(date_dir)
                        compressed_files.append(str(archive_path))
                        
                        logger.info(f"Compressed backup: {archive_path}")
                        
                except ValueError:
                    logger.warning(f"Invalid date directory name: {date_dir.name}")
                    continue
                except Exception as e:
                    logger.error(f"Error compressing backup for {date_dir.name}: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"Error during backup compression: {e}")
        
        return compressed_files
    
    def get_backup_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the backup storage.
        
        Returns:
            Dictionary containing backup statistics
        """
        if not self.backup_enabled:
            return {'enabled': False}
        
        backup_root = Path(self.backup_path)
        stats = {
            'enabled': True,
            'backup_path': str(backup_root),
            'total_size_bytes': 0,
            'daily_directories': 0,
            'total_files': 0,
            'categories': {}
        }
        
        try:
            if not backup_root.exists():
                return stats
            
            for item in backup_root.rglob('*'):
                if item.is_file():
                    stats['total_size_bytes'] += item.stat().st_size
                    stats['total_files'] += 1
                    
                    # Track by category
                    if len(item.parts) >= 3:  # backup/date/category/file
                        category = item.parts[-2]
                        if category not in stats['categories']:
                            stats['categories'][category] = {'files': 0, 'size_bytes': 0}
                        stats['categories'][category]['files'] += 1
                        stats['categories'][category]['size_bytes'] += item.stat().st_size
                
                elif item.is_dir() and item.parent == backup_root:
                    # Count daily directories
                    try:
                        datetime.strptime(item.name, '%Y-%m-%d')
                        stats['daily_directories'] += 1
                    except ValueError:
                        pass  # Not a date directory
        
        except Exception as e:
            logger.error(f"Error calculating backup stats: {e}")
        
        return stats


# Convenience functions for easy integration
def save_asin_html_backup(html_content: str, asin: str, country: str = None) -> Optional[str]:
    """
    Convenience function to save ASIN HTML backup.
    
    Args:
        html_content: HTML content to save
        asin: Amazon ASIN
        country: Country code
        
    Returns:
        Path to saved file or None
    """
    manager = HtmlBackupManager()
    additional_info = {'country': country} if country else None
    return manager.save_html_backup(html_content, asin, 'asin', additional_info)


def save_search_html_backup(html_content: str, keywords: str, country: str = None, 
                           page: int = None) -> Optional[str]:
    """
    Convenience function to save search results HTML backup.
    
    Args:
        html_content: HTML content to save
        keywords: Search keywords
        country: Country code
        page: Page number
        
    Returns:
        Path to saved file or None
    """
    manager = HtmlBackupManager()
    additional_info = {}
    if country:
        additional_info['country'] = country
    if page:
        additional_info['page'] = page
    
    return manager.save_html_backup(html_content, keywords, 'search', additional_info)


def save_bsr_html_backup(html_content: str, category: str, country: str = None) -> Optional[str]:
    """
    Convenience function to save BSR HTML backup.
    
    Args:
        html_content: HTML content to save
        category: BSR category
        country: Country code
        
    Returns:
        Path to saved file or None
    """
    manager = HtmlBackupManager()
    additional_info = {'country': country} if country else None
    return manager.save_html_backup(html_content, category, 'bsr', additional_info) 