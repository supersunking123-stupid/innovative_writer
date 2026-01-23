#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修复代码中的全角括号"""

import os
import re

def fix_file(filepath):
    """修复单个文件中的全角括号"""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    
    # 替换全角括号为半角括号
    content = content.replace('（', '(')
    content = content.replace('）', ')')
    
    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ 已修复: {filepath}")
        return True
    else:
        print(f"⏭️  无需修复: {filepath}")
        return False

def main():
    """主函数"""
    files_to_check = [
        'main.py',
        'ai_agents.py',
        'config_manager.py'
    ]
    
    fixed_count = 0
    for filename in files_to_check:
        if os.path.exists(filename):
            if fix_file(filename):
                fixed_count += 1
        else:
            print(f"⚠️  文件不存在: {filename}")
    
    print(f"\n🎉 完成！共修复 {fixed_count} 个文件")

if __name__ == '__main__':
    main()

