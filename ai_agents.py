from openai import OpenAI
from typing import Optional, List, Dict, Tuple
from config_manager import ModelConfig
import json
import re

class AIAgent:
    """AI助手基类"""

    def __init__(self, api_config: ModelConfig, model_name: str, role: str, temperature: float = 0.7, thinking_mode: str = None):
        self.api_config = api_config
        self.model_name = model_name
        self.role = role
        self.temperature = temperature
        self.thinking_mode = thinking_mode
        self.conversation_history: List[Dict] = []

        # 延迟初始化客户端
        self.client = None

    @staticmethod
    def extract_thinking_from_content(content: str) -> Tuple[str, str]:
        """从内容中提取thinking部分（支持DeepSeek R1等模型的<think>标签）

        Args:
            content: 完整的响应内容

        Returns:
            (thinking_content, final_content) 元组
        """
        # 匹配 <think>...</think> 标签（支持换行）
        think_pattern = r'<think>(.*?)</think>'
        match = re.search(think_pattern, content, re.DOTALL | re.IGNORECASE)

        if match:
            thinking = match.group(1).strip()
            # 移除thinking部分，获取最终内容
            final_content = re.sub(think_pattern, '', content, flags=re.DOTALL | re.IGNORECASE).strip()
            return thinking, final_content

        # 如果没有找到<think>标签，返回空thinking和完整内容
        return "", content
    
    def _ensure_client(self):
        """确保客户端已初始化"""
        if self.client is None:
            self.client = OpenAI(
                api_key=self.api_config.api_key,
                base_url=self.api_config.api_base,
                timeout=600.0  # 10分钟超时，适配reasoning模型的长时间生成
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
            # 构建基础参数
            params = {
                "model": self.model_name,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": 8192
            }

            # 如果是doubao-seed模型且设置了thinking_mode，添加extra_body参数
            if self.thinking_mode and self.model_name.startswith("doubao-seed"):
                # 将thinking_mode映射到reasoning_effort
                thinking_mode_map = {
                    "no-think": "minimal",
                    "think-low": "low",
                    "think-medium": "medium",
                    "think-high": "high"
                }
                reasoning_effort = thinking_mode_map.get(self.thinking_mode, "medium")
                params["extra_body"] = {"reasoning_effort": reasoning_effort}

            response = self.client.chat.completions.create(**params)

            assistant_message = response.choices[0].message.content

            # 保存对话历史
            self.conversation_history.append({"role": "user", "content": message})
            self.conversation_history.append({"role": "assistant", "content": assistant_message})

            return assistant_message

        except Exception as e:
            return f"错误: {str(e)}"

    def chat_stream(
        self,
        message: str,
        system_prompt: Optional[str] = None,
        thinking_placeholder=None,
        content_placeholder=None
    ):
        """发送消息并获取流式回复，支持thinking功能

        Args:
            message: 用户消息
            system_prompt: 系统提示词
            thinking_placeholder: Streamlit占位符，用于显示思考过程
            content_placeholder: Streamlit占位符，用于显示最终内容

        Returns:
            完整的助手回复消息（包含thinking，如果有的话）
        """
        self._ensure_client()

        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        # 添加历史对话
        messages.extend(self.conversation_history)

        # 添加当前消息
        messages.append({"role": "user", "content": message})

        try:
            # 构建基础参数
            params = {
                "model": self.model_name,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": 8192,
                "stream": True
            }

            # 如果是doubao-seed模型且设置了thinking_mode，添加extra_body参数
            if self.thinking_mode and self.model_name.startswith("doubao-seed"):
                # 将thinking_mode映射到reasoning_effort
                thinking_mode_map = {
                    "no-think": "minimal",
                    "think-low": "low",
                    "think-medium": "medium",
                    "think-high": "high"
                }
                reasoning_effort = thinking_mode_map.get(self.thinking_mode, "medium")
                params["extra_body"] = {"reasoning_effort": reasoning_effort}

            stream = self.client.chat.completions.create(**params)

            full_message = ""  # 完整消息（包含thinking）
            reasoning_content = ""  # OpenAI o1 的 reasoning_content
            main_content = ""  # 主要内容
            chunk_count = 0  # 调试：统计接收的chunk数量

            # 是否在 <think> 标签内
            in_think_tag = False
            current_thinking = ""  # DeepSeek R1 的thinking内容
            current_content = ""  # DeepSeek R1 的最终内容

            # 逐块接收并显示
            for chunk in stream:
                chunk_count += 1
                # 处理 OpenAI o1 的 reasoning_content
                if hasattr(chunk.choices[0].delta, 'reasoning_content') and chunk.choices[0].delta.reasoning_content:
                    reasoning_chunk = chunk.choices[0].delta.reasoning_content
                    reasoning_content += reasoning_chunk
                    if thinking_placeholder:
                        thinking_placeholder.markdown(f"**🤔 模型思考中...**\n\n{reasoning_content}")

                # 处理常规 content
                if chunk.choices[0].delta.content is not None:
                    content_chunk = chunk.choices[0].delta.content
                    full_message += content_chunk
                    main_content += content_chunk

                    # 检测 DeepSeek R1 的 <think> 标签
                    # 实时解析thinking和content
                    temp_thinking, temp_content = self.extract_thinking_from_content(full_message)

                    # 更新显示
                    if temp_thinking:
                        # 发现了thinking内容
                        if thinking_placeholder:
                            thinking_placeholder.markdown(f"**🤔 模型思考中...**\n\n{temp_thinking}")
                        if content_placeholder:
                            content_placeholder.markdown(temp_content if temp_content else "*生成中...*")
                    else:
                        # 没有thinking标签，直接显示内容
                        if content_placeholder:
                            content_placeholder.markdown(full_message)
                        elif thinking_placeholder:
                            # 向后兼容：如果只提供了thinking_placeholder，就用它显示全部内容
                            thinking_placeholder.markdown(full_message)

            # 流式输出完成，显示统计信息
            print(f"[调试] 流式输出完成 - 接收chunks: {chunk_count}, 总字符数: {len(full_message)}, 总字数: {len(full_message.replace(' ', ''))}")

            # 保存对话历史（保存完整消息，包括thinking）
            self.conversation_history.append({"role": "user", "content": message})
            self.conversation_history.append({"role": "assistant", "content": full_message})

            return full_message

        except Exception as e:
            error_msg = f"错误: {str(e)}"
            print(f"[错误] 流式输出异常: {error_msg}")  # 调试：打印错误信息
            if content_placeholder:
                content_placeholder.error(error_msg)
            elif thinking_placeholder:
                thinking_placeholder.error(error_msg)
            return error_msg

    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []


class EditorAgent(AIAgent):
    """主编AI助手"""

    def __init__(self, api_config: ModelConfig, model_name: str, temperature: float = 0.7, thinking_mode: str = None):
        super().__init__(api_config, model_name, "主编", temperature, thinking_mode)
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
        chapter_history: str,
        user_suggestions: str,
        chapter_num: int,
        thinking_placeholder=None,
        content_placeholder=None
    ) -> str:
        """为写手生成写作提示词

        Args:
            thinking_placeholder: Streamlit占位符，用于显示主编的思考过程
            content_placeholder: Streamlit占位符，用于显示生成的提示词
        """

        # 构建主要内容（给写手的材料）
        base_message = f"""请根据以下信息，为写手生成第{chapter_num}章的详细写作提示词：

【剧情提纲】
{plot_outline}

【人物设定】
{character_settings}

【世界观设定】
{world_settings}

【历史章节概要】
{chapter_history}

请生成一个详细的写作提示词，包括：
1. 本章的主要情节点
2. 涉及的主要人物及其状态
3. 场景描述要点
4. 需要注意的世界观细节
5. 写作风格和氛围建议
6. 与前面章节的衔接要点（如果有历史章节）
"""

        # 如果有用户建议，作为额外的参考信息添加（但明确说明不需要在提示词中体现）
        if user_suggestions and user_suggestions.strip():
            message = base_message + f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚠️ 以下是用户的创作建议，仅供你参考，帮助你更好地理解用户的创作意图。
你在生成给写手的提示词时，不需要将这些建议明确写入或转述，但可以在构思提示词时将其作为参考因素。

【用户创作建议（仅供主编参考）】
{user_suggestions}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        else:
            message = base_message

        # 如果提供了占位符，使用流式输出
        if thinking_placeholder or content_placeholder:
            return self.chat_stream(
                message,
                self.system_prompt,
                thinking_placeholder=thinking_placeholder,
                content_placeholder=content_placeholder
            )
        else:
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

    def generate_chapter_summary(
        self,
        content: str,
        plot_outline: str,
        character_settings: str,
        world_settings: str,
        chapter_num: int
    ) -> str:
        """生成章节内容概要

        Returns:
            章节概要文本
        """

        message = f"""你在写一份剧情摘要，只要提炼和总结剧情，去除里面多余的描写和对话，不需要对文章内容进行分析和评论。

请为以下第{chapter_num}章的内容生成一个简洁的概要：

【章节内容】
{content}

【剧情提纲】
{plot_outline}

【人物设定】
{character_settings}

【世界观设定】
{world_settings}

请生成一个200-300字的概要，包括：
1. 本章的主要情节发展
2. 重要的人物行动和互动
3. 关键的情节转折点
4. 对后续情节的影响

注意：概要应该简洁明了，便于后续章节创作时快速了解前情。直接输出概要内容，不要添加额外说明。
"""

        return self.chat(message, self.system_prompt)


class WriterAgent(AIAgent):
    """写手AI助手"""

    def __init__(self, api_config: ModelConfig, model_name: str, temperature: float = 0.8, thinking_mode: str = None):
        super().__init__(api_config, model_name, "写手", temperature, thinking_mode)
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
    
    def write_chapter(
        self,
        prompt: str,
        chapter_num: int,
        previous_chapter_final: str = "",
        thinking_placeholder=None,
        content_placeholder=None
    ) -> str:
        """根据提示词创作章节

        Args:
            prompt: 主编提供的写作提示词
            chapter_num: 章节编号
            previous_chapter_final: 上一章的最终版本内容（用于保持文风连贯）
            thinking_placeholder: Streamlit占位符，用于显示写手的思考过程
            content_placeholder: Streamlit占位符，用于显示生成的章节内容
        """

        # 构建基础消息
        base_message = f"""请根据以下提示词，创作第{chapter_num}章的内容：

{prompt}

要求：
1. 字数控制在2000-3000字
2. 情节完整，有起承转合
3. 人物形象鲜明
4. 描写生动细腻
5. 直接输出章节内容，不要添加额外说明
"""

        # 如果有上一章的final版本，添加文风参考
        if previous_chapter_final and previous_chapter_final.strip():
            message = base_message + f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📖 以下是上一章的最终版本，请仔细阅读并参考其文风、叙事节奏和写作风格，
确保本章与上一章保持连贯一致的文学风格。

【上一章最终版本】
{previous_chapter_final}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

请开始创作：
"""
        else:
            message = base_message + "\n请开始创作："

        # 如果提供了占位符，使用流式输出
        if thinking_placeholder or content_placeholder:
            return self.chat_stream(
                message,
                self.system_prompt,
                thinking_placeholder=thinking_placeholder,
                content_placeholder=content_placeholder
            )
        else:
            return self.chat(message, self.system_prompt)
    
    def rewrite_chapter(
        self,
        original_content: str,
        feedback: str,
        chapter_num: int,
        previous_chapter_final: str = "",
        thinking_placeholder=None,
        content_placeholder=None
    ) -> str:
        """根据反馈重写章节

        Args:
            original_content: 原始内容
            feedback: 主编的反馈意见
            chapter_num: 章节编号
            previous_chapter_final: 上一章的最终版本内容（用于保持文风连贯）
            thinking_placeholder: Streamlit占位符，用于显示写手的思考过程
            content_placeholder: Streamlit占位符，用于显示修改后的章节内容
        """

        # 构建基础消息
        base_message = f"""请根据主编的反馈意见，重写第{chapter_num}章：

【原始内容】
{original_content}

【主编反馈】
{feedback}

请修改内容，解决主编指出的所有问题。"""

        # 如果有上一章的final版本，添加文风参考
        if previous_chapter_final and previous_chapter_final.strip():
            message = base_message + f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📖 以下是上一章的最终版本，请在修改时也参考其文风和写作风格，
确保修改后的内容与上一章保持文风一致。

【上一章最终版本】
{previous_chapter_final}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

直接输出修改后的章节内容：
"""
        else:
            message = base_message + "\n\n直接输出修改后的章节内容："

        # 如果提供了占位符，使用流式输出
        if thinking_placeholder or content_placeholder:
            return self.chat_stream(
                message,
                self.system_prompt,
                thinking_placeholder=thinking_placeholder,
                content_placeholder=content_placeholder
            )
        else:
            return self.chat(message, self.system_prompt)

