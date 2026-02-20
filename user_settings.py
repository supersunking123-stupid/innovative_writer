import json
import os
from typing import Dict, Optional
from pathlib import Path


class UserSettings:
    """用户设置管理器，负责保存和加载用户的偏好设置"""

    def __init__(self, settings_file: str = ".user_settings.json"):
        self.settings_file = settings_file
        self.settings: Dict = {}
        self.load_settings()

    def load_settings(self):
        """从文件加载用户设置"""
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    self.settings = json.load(f)
            except Exception as e:
                print(f"加载用户设置失败: {str(e)}")
                self.settings = {}
        else:
            self.settings = self._get_default_settings()

    def save_settings(self):
        """保存用户设置到文件"""
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存用户设置失败: {str(e)}")

    def _get_default_settings(self) -> Dict:
        """获取默认设置"""
        return {
            "editor_api": "",
            "editor_model": "",
            "editor_temperature": 0.7,
            "editor_thinking_mode": "think-medium",
            "writer_api": "",
            "writer_model": "",
            "writer_temperature": 0.8,
            "writer_thinking_mode": "think-medium",
            "settings_dir": "",
            "output_dir": "outputs/chapters",
            "chapter_num": 1,
            "start_chapter": 1,
            "end_chapter": 1,
            "max_iterations": 5
        }

    def get(self, key: str, default=None):
        """获取设置值"""
        return self.settings.get(key, default)

    def set(self, key: str, value):
        """设置值"""
        self.settings[key] = value

    def update(self, **kwargs):
        """批量更新设置"""
        for key, value in kwargs.items():
            self.settings[key] = value
        self.save_settings()

    def get_editor_api(self) -> str:
        """获取主编API设置"""
        return self.settings.get("editor_api", "")

    def get_editor_model(self) -> str:
        """获取主编模型设置"""
        return self.settings.get("editor_model", "")

    def get_writer_api(self) -> str:
        """获取写手API设置"""
        return self.settings.get("writer_api", "")

    def get_writer_model(self) -> str:
        """获取写手模型设置"""
        return self.settings.get("writer_model", "")

    def get_settings_dir(self) -> str:
        """获取设定文件目录"""
        return self.settings.get("settings_dir", "")

    def get_chapter_num(self) -> int:
        """获取章节编号"""
        return self.settings.get("chapter_num", 1)

    def get_max_iterations(self) -> int:
        """获取最大迭代次数"""
        return self.settings.get("max_iterations", 5)

    def get_start_chapter(self) -> int:
        """获取起始章节编号"""
        return self.settings.get("start_chapter", 1)

    def get_end_chapter(self) -> int:
        """获取结束章节编号"""
        return self.settings.get("end_chapter", 1)

    def get_output_dir(self) -> str:
        """获取输出文件目录"""
        return self.settings.get("output_dir", "outputs/chapters")

    def get_editor_temperature(self) -> float:
        """获取主编temperature"""
        return self.settings.get("editor_temperature", 0.7)

    def get_writer_temperature(self) -> float:
        """获取写手temperature"""
        return self.settings.get("writer_temperature", 0.8)

    def get_editor_thinking_mode(self) -> str:
        """获取主编thinking_mode"""
        return self.settings.get("editor_thinking_mode", "think-medium")

    def get_writer_thinking_mode(self) -> str:
        """获取写手thinking_mode"""
        return self.settings.get("writer_thinking_mode", "think-medium")
