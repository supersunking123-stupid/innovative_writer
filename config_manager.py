import os
from typing import Dict, List, Optional
from dataclasses import dataclass
from openai import OpenAI

@dataclass
class ModelConfig:
    """模型配置"""
    name: str
    api_key: str
    api_base: str
    model_name: str = ""  # 可选，用于预设模型

class ConfigManager:
    """配置管理器，负责读取和管理.key_env文件"""
    
    def __init__(self, env_file: str = ".key_env"):
        self.env_file = env_file
        self.api_configs: Dict[str, ModelConfig] = {}
        self.load_config()
    
    def load_config(self):
        """从.key_env文件加载配置"""
        if not os.path.exists(self.env_file):
            # 创建示例配置文件
            self._create_example_config()
            print(f"已创建示例配置文件: {self.env_file}，请填写API密钥")
            return
        
        with open(self.env_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        current_api = None
        temp_config = {}
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            if line.startswith('[') and line.endswith(']'):
                # 保存上一个配置
                if current_api and temp_config:
                    self._add_api_config(current_api, temp_config)
                
                # 开始新的配置
                current_api = line[1:-1]
                temp_config = {}
            elif '=' in line:
                key, value = line.split('=', 1)
                temp_config[key.strip()] = value.strip()
        
        # 保存最后一个配置
        if current_api and temp_config:
            self._add_api_config(current_api, temp_config)
    
    def _add_api_config(self, name: str, config: Dict):
        """添加API配置"""
        if 'API_KEY' in config and 'API_BASE' in config:
            self.api_configs[name] = ModelConfig(
                name=name,
                api_key=config['API_KEY'],
                api_base=config['API_BASE'],
                model_name=config.get('MODEL_NAME', '')
            )
    
    def _create_example_config(self):
        """创建示例配置文件"""
        example_config = """# AI写作工具配置文件
# 格式说明：
# [API服务名称]
# API_KEY=你的API密钥
# API_BASE=API基础地址
# MODEL_NAME=默认模型名称（可选）

[OpenAI]
API_KEY=sk-your-api-key-here
API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4

[DeepSeek]
API_KEY=sk-your-deepseek-key
API_BASE=https://api.deepseek.com/v1
MODEL_NAME=deepseek-chat

[本地Ollama]
API_KEY=ollama
API_BASE=http://localhost:11434/v1
MODEL_NAME=llama2

[智谱AI]
API_KEY=your-zhipu-key
API_BASE=https://open.bigmodel.cn/api/paas/v4
MODEL_NAME=glm-4
"""
        with open(self.env_file, 'w', encoding='utf-8') as f:
            f.write(example_config)
    
    def get_api_names(self) -> List[str]:
        """获取所有可用API名称"""
        return list(self.api_configs.keys())
    
    def get_api_config(self, name: str) -> Optional[ModelConfig]:
        """获取指定API的配置"""
        return self.api_configs.get(name)
    
    def get_available_models(self, api_name: str) -> List[str]:
        """获取指定API的可用模型列表"""
        config = self.get_api_config(api_name)
        if not config:
            return []
        
        try:
            client = OpenAI(
                api_key=config.api_key,
                base_url=config.api_base,
                timeout=10.0
            )
            
            # 尝试获取模型列表
            models = client.models.list()
            model_list = [model.id for model in models.data]
            
            # 如果有预设模型且不在列表中，添加它
            if config.model_name and config.model_name not in model_list:
                model_list.insert(0, config.model_name)
            
            return sorted(model_list)
        
        except Exception as e:
            print(f"获取模型列表失败: {str(e)}")
            # 如果获取失败，返回预设模型
            if config.model_name:
                return [config.model_name]
            return []

