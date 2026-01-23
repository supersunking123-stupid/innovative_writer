from openai import OpenAI
from typing import Optional, List, Dict
from config_manager import ModelConfig
import json

class AIAgent:
    """AI助手基类"""
    
    def __init__(self, api_config: ModelConfig, model_name: str, role: str):
        self.api_config = api_config
        self.model_name = model_name
        self.role = role
        self.conversation_history: List[Dict] = []
        
        # 延迟初始化客户端
        self.client = None
    
    def _ensure_client(self):
        """确保客户端已初始化"""
        if self.client is None:
            self.client = OpenAI(
                api_key=self.api_config.api_key,
                base_url=self.api_config.api_base,
                timeout=60.0
            )
    
    def chat(self, message: str, system_prompt: Optional[str] = None) -> str:
        """发送消息并获取回复"""
        self._ensure_client()
        
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # 添加历史对话
        messages.extend(self.conversation_history)
        
        # 添加当前消息
        messages.append({"role": "user", "content": message})
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.7,
                max_tokens=4000
            )
            
            assistant_message = response.choices[0].message.content
            
            # 保存对话历史
            self.conversation_history.append({"role": "user", "content": message})
            self.conversation_history.append({"role": "assistant", "content": assistant_message})
            
            return assistant_message
        
        except Exception as e:
            return f"错误: {str(e)}"
    
    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []


class EditorAgent(AIAgent):
    """主编AI助手"""
    
    def __init__(self, api_config: ModelConfig, model_name: str):
        super().__init__(api_config, model_name, "主编")
        self.system_prompt = """你是一位经验丰富的小说主编。你的职责包括：
1. 根据用户提供的设定和要求，为写手生成详细、准确的写作提示词
2. 审查写手的作品，确保内容符合剧情提纲、人物设定和世界观设定
3. 如果发现问题，给出具体的修改意见
4. 保持专业、严谨的态度，确保作品质量

在审查时，重点关注：
- 情节是否符合提纲
- 人物行为是否符合设定
- 世界观元素是否一致
- 逻辑是否合理
"""
    
    def generate_prompt_for_writer(
        self, 
        plot_outline: str, 
        character_settings: str,
        world_settings: str,
        user_suggestions: str,
        chapter_num: int
    ) -> str:
        """为写手生成写作提示词"""
        
        message = f"""请根据以下信息，为写手生成第{chapter_num}章的详细写作提示词：

【剧情提纲】
{plot_outline}

【人物设定】
{character_settings}

【世界观设定】
{world_settings}

【用户创作建议】
{user_suggestions}

请生成一个详细的写作提示词，包括：
1. 本章的主要情节点
2. 涉及的主要人物及其状态
3. 场景描述要点
4. 需要注意的世界观细节
5. 写作风格和氛围建议
"""
        
        return self.chat(message, self.system_prompt)
    
    def review_content(
        self,
        content: str,
        plot_outline: str,
        character_settings: str,
        world_settings: str,
        chapter_num: int
    ) -> tuple:
        """审查写手的作品
        
        Returns:
            (是否通过, 反馈意见)
        """
        
        message = f"""请审查以下第{chapter_num}章的内容，检查是否符合设定要求：

【待审查内容】
{content}

【剧情提纲】
{plot_outline}

【人物设定】
{character_settings}

【世界观设定】
{world_settings}

请以JSON格式返回审查结果：
{{
    "approved": true/false,
    "feedback": "详细的审查意见"
}}

如果内容完全符合要求，approved为true，feedback给予肯定评价。
如果有问题，approved为false，feedback中详细指出问题并给出修改建议。
"""
        
        response = self.chat(message, self.system_prompt)
        
        try:
            # 尝试解析JSON
            # 先提取JSON部分（可能包含在markdown代码块中）
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0].strip()
            else:
                json_str = response
            
            result = json.loads(json_str)
            return result.get("approved", False), result.get("feedback", "无反馈")
        except:
            # 如果解析失败，根据关键词判断
            if "通过" in response or "符合" in response or "approved" in response.lower():
                return True, response
            else:
                return False, response


class WriterAgent(AIAgent):
    """写手AI助手"""
    
    def __init__(self, api_config: ModelConfig, model_name: str):
        super().__init__(api_config, model_name, "写手")
        self.system_prompt = """你是一位才华横溢的小说作家。你的职责是：
1. 根据主编提供的写作提示词创作内容
2. 确保内容符合所有设定要求
3. 根据主编的修改意见进行重写
4. 保持文笔流畅、情节生动

在写作时，注意：
- 严格遵守设定，不要擅自创造未设定的内容
- 保持人物性格一致
- 情节发展要自然合理
- 注重细节描写和情感刻画
"""
    
    def write_chapter(self, prompt: str, chapter_num: int) -> str:
        """根据提示词创作章节"""
        
        message = f"""请根据以下提示词，创作第{chapter_num}章的内容：

{prompt}

要求：
1. 字数控制在2000-3000字
2. 情节完整，有起承转合
3. 人物形象鲜明
4. 描写生动细腻
5. 直接输出章节内容，不要添加额外说明

请开始创作：
"""
        
        return self.chat(message, self.system_prompt)
    
    def rewrite_chapter(self, original_content: str, feedback: str, chapter_num: int) -> str:
        """根据反馈重写章节"""
        
        message = f"""请根据主编的反馈意见，重写第{chapter_num}章：

【原始内容】
{original_content}

【主编反馈】
{feedback}

请修改内容，解决主编指出的所有问题。直接输出修改后的章节内容：
"""
        
        return self.chat(message, self.system_prompt)

