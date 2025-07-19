#!/usr/bin/env python3
"""
Amazon账号配置迁移工具

将现有的单账号配置结构迁移到新的多账号配置结构
"""

import json
import os
import sys
import argparse
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

def load_config(config_path: str) -> Dict[str, Any]:
    """加载配置文件"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config from {config_path}: {e}")
        sys.exit(1)

def backup_config(config_path: str) -> str:
    """备份原始配置文件"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = f"{config_path}.backup_{timestamp}"
    shutil.copy2(config_path, backup_path)
    print(f"Backed up original config to: {backup_path}")
    return backup_path

def migrate_to_multi_account(old_config: Dict[str, Any]) -> Dict[str, Any]:
    """将旧配置迁移到新的多账号结构"""
    new_config = old_config.copy()
    
    # 检查是否已经是新格式
    if 'amazon_accounts' in old_config:
        print("Configuration already in new format")
        return new_config
    
    # 提取旧的amazon_login配置
    amazon_login = old_config.get('amazon_login', {})
    country_profiles = old_config.get('country_profiles', {})
    browser_profile_path = old_config.get('browser_profile_path', '')
    
    # 创建默认账号配置
    default_account = {
        "enabled": True,
        "name": "Primary Account (Migrated)",
        "login": {
            "email": amazon_login.get('email', ''),
            "password": amazon_login.get('password', '')
        },
        "country_profiles": {},
        "proxy": {
            "enabled": True,
            "proxy_name": "aliyun_external_proxy"  # 使用现有的默认代理
        },
        "login_state_storage": amazon_login.get('login_state_storage', {
            "local_path": "./login_states/account1",
            "cloud_path": "/opt/yuwen-scrawler/login_states/account1",
            "state_files": {
                "US": "amazon_state_us.json",
                "CA": "amazon_state_ca.json", 
                "UK": "amazon_state_uk.json",
                "DE": "amazon_state_de.json",
                "FR": "amazon_state_fr.json",
                "IT": "amazon_state_it.json",
                "ES": "amazon_state_es.json"
            }
        })
    }
    
    # 迁移country_profiles配置
    for country, profile_path in country_profiles.items():
        # 如果profile_path是相对于browser_profile_path的，就使用完整路径
        if browser_profile_path and not os.path.isabs(profile_path):
            full_path = os.path.join(browser_profile_path, profile_path)
        else:
            full_path = profile_path
        
        # 为第一个账号创建专用目录路径
        if browser_profile_path:
            account_profile_path = os.path.join(browser_profile_path, "account1", country.lower())
        else:
            account_profile_path = full_path
            
        default_account["country_profiles"][country] = account_profile_path
    
    # 更新login_state_storage路径为account1专用
    if "login_state_storage" in default_account:
        storage = default_account["login_state_storage"]
        if isinstance(storage, dict):
            storage["local_path"] = "./login_states/account1"
            storage["cloud_path"] = "/opt/yuwen-scrawler/login_states/account1"
    
    # 创建新的配置结构
    new_config["amazon_accounts"] = {
        "account_1": default_account
    }
    
    # 添加账号轮转配置
    new_config["account_rotation"] = {
        "strategy": "round_robin",
        "enabled": True,
        "max_tasks_per_account": 100,
        "cooldown_minutes": 30,
        "health_check_interval": 300
    }
    
    # 保留原有配置作为向后兼容
    # 但标记为deprecated
    new_config["_legacy_config"] = {
        "amazon_login": amazon_login,
        "country_profiles": country_profiles,
        "browser_profile_path": browser_profile_path,
        "_note": "Legacy configuration kept for backward compatibility. Use amazon_accounts instead."
    }
    
    return new_config

def validate_new_config(config: Dict[str, Any]) -> bool:
    """验证新配置的有效性"""
    errors = []
    
    # 检查必需的顶级字段
    if 'amazon_accounts' not in config:
        errors.append("Missing 'amazon_accounts' field")
        return False
    
    accounts = config['amazon_accounts']
    if not isinstance(accounts, dict) or len(accounts) == 0:
        errors.append("'amazon_accounts' must be a non-empty dictionary")
    
    # 验证每个账号配置
    for account_id, account_config in accounts.items():
        if not isinstance(account_config, dict):
            errors.append(f"Account '{account_id}' must be a dictionary")
            continue
            
        # 检查必需字段
        required_fields = ['enabled', 'name', 'login', 'country_profiles']
        for field in required_fields:
            if field not in account_config:
                errors.append(f"Account '{account_id}' missing required field: {field}")
        
        # 验证登录配置
        login_config = account_config.get('login', {})
        if not login_config.get('email') or not login_config.get('password'):
            errors.append(f"Account '{account_id}' missing email or password")
        
        # 验证country_profiles
        country_profiles = account_config.get('country_profiles', {})
        if not isinstance(country_profiles, dict):
            errors.append(f"Account '{account_id}' country_profiles must be a dictionary")
    
    # 验证轮转配置
    rotation_config = config.get('account_rotation', {})
    if 'strategy' in rotation_config:
        valid_strategies = ['round_robin', 'random', 'least_used']
        if rotation_config['strategy'] not in valid_strategies:
            errors.append(f"Invalid rotation strategy. Must be one of: {valid_strategies}")
    
    if errors:
        print("Configuration validation errors:")
        for error in errors:
            print(f"  - {error}")
        return False
    
    print("Configuration validation passed")
    return True

def create_example_multi_account_config() -> Dict[str, Any]:
    """创建示例多账号配置"""
    return {
        "amazon_accounts": {
            "account_1": {
                "enabled": True,
                "name": "Primary Account",
                "login": {
                    "email": "your_email@example.com",
                    "password": "<your_password>"
                },
                "country_profiles": {
                    "US": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/us",
                    "CA": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/ca",
                    "UK": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/uk",
                    "DE": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/de",
                    "FR": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/fr",
                    "IT": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/it",
                    "ES": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account1/es"
                },
                "proxy": {
                    "enabled": True,
                    "proxy_name": "aliyun_external_proxy"
                },
                "login_state_storage": {
                    "local_path": "./login_states/account1",
                    "cloud_path": "/opt/yuwen-scrawler/login_states/account1",
                    "state_files": {
                        "US": "amazon_state_us.json",
                        "CA": "amazon_state_ca.json",
                        "UK": "amazon_state_uk.json",
                        "DE": "amazon_state_de.json",
                        "FR": "amazon_state_fr.json",
                        "IT": "amazon_state_it.json",
                        "ES": "amazon_state_es.json"
                    }
                }
            },
            "account_2": {
                "enabled": False,
                "name": "Secondary Account",
                "login": {
                    "email": "account2@example.com",
                    "password": "password2"
                },
                "country_profiles": {
                    "US": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/us",
                    "CA": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/ca",
                    "UK": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/uk",
                    "DE": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/de",
                    "FR": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/fr",
                    "IT": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/it",
                    "ES": "/Users/victor/Library/Application Support/Google/Chrome/scrape/account2/es"
                },
                "proxy": {
                    "enabled": False
                },
                "login_state_storage": {
                    "local_path": "./login_states/account2",
                    "cloud_path": "/opt/yuwen-scrawler/login_states/account2",
                    "state_files": {
                        "US": "amazon_state_us.json",
                        "CA": "amazon_state_ca.json",
                        "UK": "amazon_state_uk.json",
                        "DE": "amazon_state_de.json",
                        "FR": "amazon_state_fr.json",
                        "IT": "amazon_state_it.json",
                        "ES": "amazon_state_es.json"
                    }
                }
            }
        },
        "account_rotation": {
            "strategy": "round_robin",
            "enabled": True,
            "max_tasks_per_account": 100,
            "cooldown_minutes": 30,
            "health_check_interval": 300
        }
    }

def save_config(config: Dict[str, Any], config_path: str, dry_run: bool = False) -> bool:
    """保存配置文件"""
    if dry_run:
        print(f"DRY RUN: Would save migrated config to: {config_path}")
        print("Preview of migrated config:")
        print(json.dumps(config, indent=2, ensure_ascii=False))
        return True
    
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"Migrated config saved to: {config_path}")
        return True
    except Exception as e:
        print(f"Error saving config: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description='Migrate Amazon account configuration')
    parser.add_argument('--config', default='server_config.json', 
                      help='Path to configuration file (default: server_config.json)')
    parser.add_argument('--output', help='Output path for migrated config (default: same as input)')
    parser.add_argument('--backup', action='store_true', 
                      help='Create backup of original config')
    parser.add_argument('--dry-run', action='store_true',
                      help='Show what would be migrated without making changes')
    parser.add_argument('--validate-only', action='store_true',
                      help='Only validate existing config')
    parser.add_argument('--create-example', action='store_true',
                      help='Create an example multi-account configuration')
    
    args = parser.parse_args()
    
    config_path = args.config
    output_path = args.output or config_path
    
    # 创建示例配置
    if args.create_example:
        example_config = create_example_multi_account_config()
        example_path = 'server_config.example.json'
        save_config(example_config, example_path, dry_run=False)
        print(f"Example multi-account configuration created: {example_path}")
        return
    
    # 检查配置文件是否存在
    if not os.path.exists(config_path):
        print(f"Configuration file not found: {config_path}")
        sys.exit(1)
    
    # 加载现有配置
    old_config = load_config(config_path)
    
    # 仅验证模式
    if args.validate_only:
        print(f"Validating configuration: {config_path}")
        if validate_new_config(old_config):
            print("Configuration is valid")
            sys.exit(0)
        else:
            print("Configuration validation failed")
            sys.exit(1)
    
    # 备份原始配置
    if args.backup and not args.dry_run:
        backup_config(config_path)
    
    # 迁移配置
    print(f"Migrating configuration from: {config_path}")
    new_config = migrate_to_multi_account(old_config)
    
    # 验证迁移后的配置
    if not validate_new_config(new_config):
        print("Migration failed: Invalid configuration generated")
        sys.exit(1)
    
    # 保存新配置
    if save_config(new_config, output_path, dry_run=args.dry_run):
        if not args.dry_run:
            print("Migration completed successfully!")
            print(f"Original config: {config_path}")
            print(f"Migrated config: {output_path}")
            print("\nNext steps:")
            print("1. Review the migrated configuration")
            print("2. Update Chrome profile directories if needed")
            print("3. Test the new configuration")
            print("4. Add additional accounts as needed")
    else:
        print("Migration failed")
        sys.exit(1)

if __name__ == '__main__':
    main() 