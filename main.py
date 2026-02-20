import streamlit as st
import os
# 清理代理（可选）
for key in ['http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY']:
    os.environ.pop(key, None)
from pathlib import Path
from config_manager import ConfigManager
from ai_agents import EditorAgent, WriterAgent
from user_settings import UserSettings
import json

# 页面配置
st.set_page_config(
    page_title="AI写作工具",
    page_icon="✍️",
    layout="wide"
)

# 初始化配置管理器
@st.cache_resource
def load_config():
    return ConfigManager()

config_manager = load_config()

# 初始化用户设置管理器
@st.cache_resource
def load_user_settings():
    return UserSettings()

user_settings = load_user_settings()

# 输出目录将在侧边栏配置后动态创建

# 固定的文件名
PLOT_OUTLINE_FILE = "plot_outline.txt"
CHARACTER_SETTINGS_FILE = "characters.txt"
WORLD_SETTINGS_FILE = "worldview.txt"
HISTORY_FILE = "history.json"

def read_file(file_path: str) -> str:
    """读取文件内容"""
    try:
        if not os.path.exists(file_path):
            return f"错误：文件不存在 - {file_path}"

        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"错误：读取文件失败 - {str(e)}"

def load_chapter_history(settings_dir: str) -> dict:
    """从history.json加载章节历史"""
    history_path = os.path.join(settings_dir, HISTORY_FILE)

    if not os.path.exists(history_path):
        return {}

    try:
        with open(history_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载历史文件失败: {str(e)}")
        return {}

def save_chapter_history(settings_dir: str, history: dict):
    """保存章节历史到history.json"""
    history_path = os.path.join(settings_dir, HISTORY_FILE)

    try:
        with open(history_path, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存历史文件失败: {str(e)}")

def update_chapter_summary(settings_dir: str, chapter_num: int, summary: str):
    """更新指定章节的概要"""
    history = load_chapter_history(settings_dir)

    # 更新或添加章节概要
    history[str(chapter_num)] = {
        "chapter": chapter_num,
        "summary": summary
    }

    save_chapter_history(settings_dir, history)

def get_history_context(settings_dir: str, current_chapter: int) -> str:
    """获取历史章节概要的文本格式（用于传递给AI）"""
    history = load_chapter_history(settings_dir)

    if not history:
        return "暂无历史章节。"

    # 按章节号排序
    sorted_chapters = sorted(history.items(), key=lambda x: int(x[0]))

    # 只获取当前章节之前的历史
    history_text = []
    for chapter_key, chapter_data in sorted_chapters:
        chapter_num = int(chapter_key)
        if chapter_num < current_chapter:
            summary = chapter_data.get("summary", "无概要")
            history_text.append(f"第{chapter_num}章概要：{summary}")

    if not history_text:
        return "暂无历史章节。"

    return "\n\n".join(history_text)

def validate_settings_directory(directory: str) -> tuple:
    """验证设定文件目录并返回文件路径
    
    Returns:
        (是否有效, 错误消息列表, 文件路径字典)
    """
    if not directory:
        return False, ["请输入设定文件目录路径"], {}
    
    if not os.path.exists(directory):
        return False, [f"目录不存在：{directory}"], {}
    
    if not os.path.isdir(directory):
        return False, [f"路径不是目录：{directory}"], {}
    
    # 检查三个必需文件
    files = {
        'plot_outline': os.path.join(directory, PLOT_OUTLINE_FILE),
        'characters': os.path.join(directory, CHARACTER_SETTINGS_FILE),
        'worldview': os.path.join(directory, WORLD_SETTINGS_FILE)
    }
    
    errors = []
    for file_type, file_path in files.items():
        if not os.path.exists(file_path):
            errors.append(f"缺少文件：{os.path.basename(file_path)}")
    
    if errors:
        return False, errors, {}
    
    return True, [], files

def save_chapter(chapter_num: int, content: str, iteration: int = 0, output_dir: str = "outputs/chapters"):
    """保存章节内容"""
    # 创建输出目录（如果不存在）
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    filename = f"chapter_{chapter_num}_v{iteration}.txt"
    filepath = output_path / filename

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

    return filepath

def read_previous_chapter_final(chapter_num: int, output_dir: str) -> tuple:
    """读取上一章的final版本文件，如果不存在则尝试读取最后一个生成版本

    Args:
        chapter_num: 当前章节编号
        output_dir: 输出目录

    Returns:
        (内容, 文件名) 元组，如果都不存在则返回 ("", "")
    """
    if chapter_num <= 1:
        # 第一章没有上一章
        return "", ""

    previous_chapter_num = chapter_num - 1
    output_path = Path(output_dir)

    # 1. 优先尝试读取final版本
    final_filename = f"chapter_{previous_chapter_num}_final.txt"
    final_filepath = output_path / final_filename

    if final_filepath.exists():
        try:
            with open(final_filepath, 'r', encoding='utf-8') as f:
                return f.read(), final_filename
        except Exception as e:
            print(f"读取上一章final文件失败: {str(e)}")

    # 2. 如果没有final文件，查找所有版本文件
    version_pattern = f"chapter_{previous_chapter_num}_v*.txt"
    version_files = list(output_path.glob(version_pattern))

    if version_files:
        # 解析版本号并找到最大的版本
        version_info = []
        for file in version_files:
            try:
                # 从文件名中提取版本号，例如 chapter_1_v2.txt -> 2
                version_str = file.stem.split('_v')[1]
                version_num = int(version_str)
                version_info.append((version_num, file))
            except (IndexError, ValueError):
                continue

        if version_info:
            # 按版本号排序，取最大的
            version_info.sort(key=lambda x: x[0], reverse=True)
            latest_version_num, latest_file = version_info[0]

            try:
                with open(latest_file, 'r', encoding='utf-8') as f:
                    return f.read(), latest_file.name
            except Exception as e:
                print(f"读取上一章版本文件失败: {str(e)}")

    # 3. 如果都没有找到，返回空
    return "", ""


def create_chapter(
    editor: EditorAgent,
    writer: WriterAgent,
    chapter_num: int,
    plot_outline: str,
    character_settings: str,
    world_settings: str,
    user_suggestions: str,
    settings_dir: str,
    output_dir: str,
    max_iterations: int = 5
):
    """创建章节 - 主编写手协作流程"""

    status_placeholder = st.empty()

    # 步骤0: 读取上一章的final版本（如果存在）
    previous_chapter_final = ""
    previous_chapter_source = ""

    if chapter_num > 1:
        status_placeholder.info(f"📖 正在查找第{chapter_num - 1}章的最终版本...")
        previous_chapter_final, previous_chapter_source = read_previous_chapter_final(chapter_num, output_dir)

        if previous_chapter_final:
            # 判断使用的是final版本还是生成版本
            if "final" in previous_chapter_source:
                st.success(f"✅ 已找到第{chapter_num - 1}章的最终版本（{previous_chapter_source}），写手将参考其文风")
            else:
                st.info(f"📄 未找到第{chapter_num - 1}章的final版本，使用AI生成的最后版本（{previous_chapter_source}）作为文风参考")

            with st.expander(f"📄 查看第{chapter_num - 1}章参考版本（前500字）"):
                preview = previous_chapter_final[:500]
                if len(previous_chapter_final) > 500:
                    preview += "..."
                st.text(preview)
                st.caption(f"来源文件：{previous_chapter_source}")
        else:
            st.warning(f"⚠️ 未找到第{chapter_num - 1}章的任何版本文件\n写手将在没有上一章文风参考的情况下创作")
            st.info(f"💡 提示：如果你已经完成了第{chapter_num - 1}章的修改，请将最终版本保存为 chapter_{chapter_num - 1}_final.txt 并放在输出目录中")

    # 步骤1: 读取历史章节概要
    status_placeholder.info("📚 正在读取历史章节...")
    chapter_history = get_history_context(settings_dir, chapter_num)

    with st.expander("📖 查看历史章节概要"):
        st.write(chapter_history)

    # 步骤1: 主编生成写作提示（包含历史信息）
    status_placeholder.info("📝 主编正在分析设定，生成写作提示...")

    # 创建两个容器用于分别显示主编的思考过程和生成的提示词
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**🧠 主编思考过程（实时）**")
        thinking_placeholder = st.empty()

    with col2:
        st.markdown("**📝 生成的写作提示（实时）**")
        content_placeholder = st.empty()

    writer_prompt = editor.generate_prompt_for_writer(
        plot_outline,
        character_settings,
        world_settings,
        chapter_history,
        user_suggestions,
        chapter_num,
        thinking_placeholder=thinking_placeholder,
        content_placeholder=content_placeholder
    )

    # 显示最终结果（可折叠）
    with st.expander("🎯 查看主编生成的完整写作提示词"):
        st.write(writer_prompt)
    
    # 步骤2: 写手创作初稿
    status_placeholder.info("✍️ 写手正在创作第一稿...")

    # 创建写手的思考和内容显示区域
    st.markdown("#### 写手创作中...")
    writer_col1, writer_col2 = st.columns(2)

    with writer_col1:
        st.markdown("**🧠 写手思考过程**")
        writer_thinking_area = st.empty()

    with writer_col2:
        st.markdown("**📝 章节内容**")
        writer_content_area = st.empty()

    content = writer.write_chapter(
        writer_prompt,
        chapter_num,
        previous_chapter_final,
        thinking_placeholder=writer_thinking_area,
        content_placeholder=writer_content_area
    )
    
    # 步骤3: 主编审查-写手修改循环
    for iteration in range(max_iterations):
        st.markdown(f"### 第 {iteration + 1} 稿")
        
        # 显示当前内容
        with st.expander(f"📖 查看第 {iteration + 1} 稿内容", expanded=(iteration == 0)):
            st.write(content)
        
        # 主编审查
        status_placeholder.info(f"👓 主编正在审查第 {iteration + 1} 稿...")
        approved, feedback = editor.review_content(
            content,
            plot_outline,
            character_settings,
            world_settings,
            chapter_num
        )
        
        # 显示反馈
        if approved:
            st.success(f"✅ 主编审查通过！\n\n{feedback}")
            # 保存最终稿
            final_path = save_chapter(chapter_num, content, iteration, output_dir)

            # 步骤4: 生成本章概要并保存到history.json
            status_placeholder.info("📝 主编正在生成本章概要...")
            summary = editor.generate_chapter_summary(
                content,
                plot_outline,
                character_settings,
                world_settings,
                chapter_num
            )

            # 显示概要
            with st.expander("📋 查看本章概要"):
                st.write(summary)

            # 更新历史记录
            update_chapter_summary(settings_dir, chapter_num, summary)

            status_placeholder.success(f"🎉 第{chapter_num}章创作完成！已保存至：{final_path}")
            return content, True, summary
        else:
            st.warning(f"⚠️ 主编要求修改 第{iteration + 1}次\n\n{feedback}")

            if iteration < max_iterations - 1:
                # 写手重写
                status_placeholder.info("🔄 写手正在根据反馈修改...")

                # 创建写手的思考和内容显示区域
                st.markdown(f"#### 写手修改中（第 {iteration + 2} 稿）...")
                rewrite_col1, rewrite_col2 = st.columns(2)

                with rewrite_col1:
                    st.markdown("**🧠 写手思考过程**")
                    rewrite_thinking_area = st.empty()

                with rewrite_col2:
                    st.markdown("**📝 修改后内容**")
                    rewrite_content_area = st.empty()

                content = writer.rewrite_chapter(
                    content,
                    feedback,
                    chapter_num,
                    previous_chapter_final,
                    thinking_placeholder=rewrite_thinking_area,
                    content_placeholder=rewrite_content_area
                )
                # 保存中间版本
                save_chapter(chapter_num, content, iteration, output_dir)
            else:
                st.error(f"❌ 已达到最大迭代次数 {max_iterations}次，章节创作未通过最终审核。")
                # 保存最后版本
                final_path = save_chapter(chapter_num, content, iteration, output_dir)

                # 即使未通过审核，也生成概要并保存
                status_placeholder.info("📝 主编正在生成本章概要...")
                summary = editor.generate_chapter_summary(
                    content,
                    plot_outline,
                    character_settings,
                    world_settings,
                    chapter_num
                )

                with st.expander("📋 查看本章概要"):
                    st.write(summary)

                update_chapter_summary(settings_dir, chapter_num, summary)

                status_placeholder.warning(f"⚠️ 第{chapter_num}章创作未完全通过审核，已保存最后版本至：{final_path}")
                return content, False, summary

    return content, False, ""

# ========== 主界面 ==========

st.title("✍️ AI写作工具")
st.markdown("---")

# 侧边栏 - 配置
with st.sidebar:
    st.header("⚙️ 配置")
    
    # 检查是否有可用API
    api_names = config_manager.get_api_names()
    
    if not api_names:
        st.error("❌ 未找到可用API配置！")
        st.info("请在 `.key_env` 文件中配置API密钥")
        st.stop()
    
    st.success(f"✅ 已加载 {len(api_names)} 个API配置")
    
    st.markdown("---")
    st.subheader("🤖 模型选择")
    
    # 主编模型选择
    st.markdown("**主编模型**")

    # 获取上次保存的主编API设置
    saved_editor_api = user_settings.get_editor_api()
    editor_api_index = 0
    if saved_editor_api and saved_editor_api in api_names:
        editor_api_index = api_names.index(saved_editor_api)

    editor_api = st.selectbox(
        "主编API",
        api_names,
        index=editor_api_index,
        key="editor_api",
        help="选择主编使用的API服务"
    )
    
    # 获取主编可用模型
    if editor_api:
        with st.spinner(f"正在获取 {editor_api} 的模型列表..."):
            editor_models = config_manager.get_available_models(editor_api)

        if editor_models:
            # 获取上次保存的主编模型设置
            saved_editor_model = user_settings.get_editor_model()
            editor_model_index = 0
            if saved_editor_model and saved_editor_model in editor_models:
                editor_model_index = editor_models.index(saved_editor_model)

            editor_model = st.selectbox(
                "主编模型",
                editor_models,
                index=editor_model_index,
                key="editor_model",
                help="选择主编使用的具体模型"
            )

            # 主编 temperature 设置
            saved_editor_temperature = user_settings.get_editor_temperature()
            editor_temperature = st.slider(
                "主编 Temperature",
                min_value=0.0,
                max_value=2.0,
                value=saved_editor_temperature,
                step=0.1,
                key="editor_temperature",
                help="控制主编输出的随机性。较低的值（如0.3）更确定和一致，较高的值（如1.0）更有创造性"
            )

            # 如果选择的是doubao-seed模型，显示thinking_mode选项
            if editor_model and editor_model.startswith("doubao-seed"):
                saved_editor_thinking_mode = user_settings.get_editor_thinking_mode()
                editor_thinking_mode = st.selectbox(
                    "主编 Thinking Mode",
                    ["no-think", "think-low", "think-medium", "think-high"],
                    index=["no-think", "think-low", "think-medium", "think-high"].index(saved_editor_thinking_mode)
                          if saved_editor_thinking_mode in ["no-think", "think-low", "think-medium", "think-high"] else 2,
                    key="editor_thinking_mode",
                    help="控制豆包模型的思考深度。no-think: 不思考，think-low: 低度思考，think-medium: 中度思考，think-high: 高度思考"
                )
            else:
                editor_thinking_mode = None
        else:
            st.error(f"无法获取 {editor_api} 的模型列表")
            editor_model = None
            editor_temperature = 0.7
            editor_thinking_mode = None
    
    st.markdown("---")
    
    # 写手模型选择
    st.markdown("**写手模型**")

    # 获取上次保存的写手API设置
    saved_writer_api = user_settings.get_writer_api()
    writer_api_index = 0
    if saved_writer_api and saved_writer_api in api_names:
        writer_api_index = api_names.index(saved_writer_api)

    writer_api = st.selectbox(
        "写手API",
        api_names,
        index=writer_api_index,
        key="writer_api",
        help="选择写手使用的API服务"
    )
    
    # 获取写手可用模型
    if writer_api:
        with st.spinner(f"正在获取 {writer_api} 的模型列表..."):
            writer_models = config_manager.get_available_models(writer_api)

        if writer_models:
            # 获取上次保存的写手模型设置
            saved_writer_model = user_settings.get_writer_model()
            writer_model_index = 0
            if saved_writer_model and saved_writer_model in writer_models:
                writer_model_index = writer_models.index(saved_writer_model)

            writer_model = st.selectbox(
                "写手模型",
                writer_models,
                index=writer_model_index,
                key="writer_model",
                help="选择写手使用的具体模型"
            )

            # 写手 temperature 设置
            saved_writer_temperature = user_settings.get_writer_temperature()
            writer_temperature = st.slider(
                "写手 Temperature",
                min_value=0.0,
                max_value=2.0,
                value=saved_writer_temperature,
                step=0.1,
                key="writer_temperature",
                help="控制写手输出的随机性和创造性。较低的值更保守，较高的值更有创意"
            )

            # 如果选择的是doubao-seed模型，显示thinking_mode选项
            if writer_model and writer_model.startswith("doubao-seed"):
                saved_writer_thinking_mode = user_settings.get_writer_thinking_mode()
                writer_thinking_mode = st.selectbox(
                    "写手 Thinking Mode",
                    ["no-think", "think-low", "think-medium", "think-high"],
                    index=["no-think", "think-low", "think-medium", "think-high"].index(saved_writer_thinking_mode)
                          if saved_writer_thinking_mode in ["no-think", "think-low", "think-medium", "think-high"] else 2,
                    key="writer_thinking_mode",
                    help="控制豆包模型的思考深度。no-think: 不思考，think-low: 低度思考，think-medium: 中度思考，think-high: 高度思考"
                )
            else:
                writer_thinking_mode = None
        else:
            st.error(f"无法获取 {writer_api} 的模型列表")
            writer_model = None
            writer_temperature = 0.8
            writer_thinking_mode = None
    
    st.markdown("---")
    
    # 文件目录输入
    st.subheader("📁 设定文件目录")

    # 获取上次保存的设定文件目录
    saved_settings_dir = user_settings.get_settings_dir()

    settings_dir = st.text_input(
        "设定文件目录",
        value=saved_settings_dir,
        placeholder="/path/to/settings/",
        help=f"输入包含以下文件的目录路径：\n- {PLOT_OUTLINE_FILE}\n- {CHARACTER_SETTINGS_FILE}\n- {WORLD_SETTINGS_FILE}"
    )
    
    # 验证目录
    if settings_dir:
        is_valid, errors, file_paths = validate_settings_directory(settings_dir)
        if is_valid:
            st.success("✅ 设定文件验证通过")
            with st.expander("📄 找到的文件"):
                st.write(f"- {PLOT_OUTLINE_FILE}")
                st.write(f"- {CHARACTER_SETTINGS_FILE}")
                st.write(f"- {WORLD_SETTINGS_FILE}")
        else:
            for error in errors:
                st.error(f"❌ {error}")
            file_paths = None
    else:
        file_paths = None
    
    st.markdown("---")

    # 输出目录设置
    st.subheader("📂 输出目录设置")

    # 获取上次保存的输出目录
    saved_output_dir = user_settings.get_output_dir()

    output_dir = st.text_input(
        "输出文件目录",
        value=saved_output_dir,
        placeholder="outputs/chapters",
        help="生成的章节文件将保存到此目录"
    )

    # 显示输出目录状态
    if output_dir:
        output_path = Path(output_dir)
        if output_path.exists():
            st.success(f"✅ 输出目录已存在：{output_path.absolute()}")
        else:
            st.info(f"ℹ️ 输出目录将在创作时自动创建：{output_path.absolute()}")

    st.markdown("---")

    # 章节设置
    st.subheader("📖 章节设置")

    # 单章节或批量模式选择
    creation_mode = st.radio(
        "创作模式",
        ["单章节创作", "批量创作"],
        help="选择创作单个章节还是批量创作多个章节"
    )

    if creation_mode == "单章节创作":
        chapter_num = st.number_input(
            "章节编号",
            min_value=1,
            value=user_settings.get_chapter_num(),
            help="指定要创作的章节编号"
        )
        start_chapter = chapter_num
        end_chapter = chapter_num
    else:
        col1, col2 = st.columns(2)
        with col1:
            start_chapter = st.number_input(
                "起始章节",
                min_value=1,
                value=user_settings.get_start_chapter(),
                help="指定起始章节编号"
            )
        with col2:
            end_chapter = st.number_input(
                "结束章节",
                min_value=start_chapter,
                value=max(user_settings.get_end_chapter(), start_chapter),
                help="指定结束章节编号"
            )

        total_chapters = end_chapter - start_chapter + 1
        st.info(f"📚 将创作 {total_chapters} 个章节（第 {start_chapter} 章到第 {end_chapter} 章）")

    max_iterations = st.slider(
        "最大迭代次数",
        min_value=1,
        max_value=10,
        value=user_settings.get_max_iterations(),
        help="主编审查-写手修改的最大循环次数"
    )

    # 章节间是否清空历史
    if creation_mode == "批量创作":
        clear_history = st.checkbox(
            "每章清空AI对话历史",
            value=True,
            help="勾选后每个章节开始前会清空AI的对话历史，避免上下文混乱。不勾选则保留历史以保持连贯性。"
        )

# 主区域
tab1, tab2, tab3, tab4 = st.tabs(["✍️ 创作", "🎨 写手调试", "📚 查看章节", "ℹ️ 使用说明"])

with tab1:
    st.header("开始创作")
    
    # 显示当前配置
    col1, col2 = st.columns(2)
    with col1:
        st.info(f"👔 主编：{editor_api} - {editor_model if 'editor_model' in locals() and editor_model else '未选择'}")
    with col2:
        st.info(f"✍️ 写手：{writer_api} - {writer_model if 'writer_model' in locals() and writer_model else '未选择'}")
    
    st.markdown("---")
    
    # 创作建议输入框
    user_suggestions = st.text_area(
        "💡 给主编的创作建议（可选，写手不可见）",
        height=150,
        placeholder="在这里输入对本章的特殊要求、想法或建议...\n例如：本章要突出主角的内心矛盾，节奏要紧张...\n\n注意：这些建议仅供主编参考，不会直接传递给写手。",
        help="主编会参考这些建议来理解你的创作意图，但不会在给写手的提示词中明确体现这些内容"
    )
    
    # 开始创作按钮
    if st.button("🚀 开始创作", type="primary", use_container_width=True):
        # 验证配置
        errors = []

        if not file_paths:
            errors.append("请正确配置设定文件目录")

        if 'editor_model' not in locals() or not editor_model:
            errors.append("请为主编选择模型")

        if 'writer_model' not in locals() or not writer_model:
            errors.append("请为写手选择模型")

        if not output_dir:
            errors.append("请配置输出文件目录")

        if errors:
            for error in errors:
                st.error(f"❌ {error}")
            st.stop()

        # 保存用户设置
        if creation_mode == "单章节创作":
            update_data = {
                "editor_api": editor_api,
                "editor_model": editor_model,
                "editor_temperature": editor_temperature,
                "writer_api": writer_api,
                "writer_model": writer_model,
                "writer_temperature": writer_temperature,
                "settings_dir": settings_dir,
                "output_dir": output_dir,
                "chapter_num": start_chapter,
                "max_iterations": max_iterations
            }
            # 如果有thinking_mode设置，添加到更新数据中
            if 'editor_thinking_mode' in locals() and editor_thinking_mode:
                update_data["editor_thinking_mode"] = editor_thinking_mode
            if 'writer_thinking_mode' in locals() and writer_thinking_mode:
                update_data["writer_thinking_mode"] = writer_thinking_mode
            user_settings.update(**update_data)
        else:
            update_data = {
                "editor_api": editor_api,
                "editor_model": editor_model,
                "editor_temperature": editor_temperature,
                "writer_api": writer_api,
                "writer_model": writer_model,
                "writer_temperature": writer_temperature,
                "settings_dir": settings_dir,
                "output_dir": output_dir,
                "start_chapter": start_chapter,
                "end_chapter": end_chapter,
                "max_iterations": max_iterations
            }
            # 如果有thinking_mode设置，添加到更新数据中
            if 'editor_thinking_mode' in locals() and editor_thinking_mode:
                update_data["editor_thinking_mode"] = editor_thinking_mode
            if 'writer_thinking_mode' in locals() and writer_thinking_mode:
                update_data["writer_thinking_mode"] = writer_thinking_mode
            user_settings.update(**update_data)

        # 读取文件
        with st.spinner("📖 正在读取设定文件..."):
            plot_outline = read_file(file_paths['plot_outline'])
            character_settings = read_file(file_paths['characters'])
            world_settings = read_file(file_paths['worldview'])

        # 检查文件读取是否成功
        if any(text.startswith("错误") for text in [plot_outline, character_settings, world_settings]):
            st.error("文件读取失败：")
            if plot_outline.startswith("错误"):
                st.error(plot_outline)
            if character_settings.startswith("错误"):
                st.error(character_settings)
            if world_settings.startswith("错误"):
                st.error(world_settings)
            st.stop()

        # 显示读取的设定
        with st.expander("📋 查看已读取的设定"):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown("**剧情提纲**")
                st.text(plot_outline[:200] + "..." if len(plot_outline) > 200 else plot_outline)
            with col2:
                st.markdown("**人物设定**")
                st.text(character_settings[:200] + "..." if len(character_settings) > 200 else character_settings)
            with col3:
                st.markdown("**世界观设定**")
                st.text(world_settings[:200] + "..." if len(world_settings) > 200 else world_settings)

        # 获取API配置
        editor_config = config_manager.get_api_config(editor_api)
        writer_config = config_manager.get_api_config(writer_api)

        # 初始化AI助手
        with st.spinner("🤖 正在初始化AI助手..."):
            editor = EditorAgent(
                editor_config,
                editor_model,
                editor_temperature,
                thinking_mode=editor_thinking_mode if 'editor_thinking_mode' in locals() else None
            )
            writer = WriterAgent(
                writer_config,
                writer_model,
                writer_temperature,
                thinking_mode=writer_thinking_mode if 'writer_thinking_mode' in locals() else None
            )

        st.success("✅ AI助手已就绪！")
        st.markdown("---")

        # 批量创作流程
        total_chapters = end_chapter - start_chapter + 1

        if total_chapters > 1:
            st.subheader(f"📚 批量创作：第 {start_chapter} 章到第 {end_chapter} 章（共 {total_chapters} 章）")

            # 总体进度条
            overall_progress = st.progress(0)
            overall_status = st.empty()

            # 统计信息
            success_count = 0
            failed_chapters = []

            # 遍历章节
            for idx, current_chapter in enumerate(range(start_chapter, end_chapter + 1)):
                # 更新总体进度
                progress = idx / total_chapters
                overall_progress.progress(progress)
                overall_status.info(f"📖 正在创作第 {current_chapter} 章（{idx + 1}/{total_chapters}）...")

                # 如果设置了清空历史，则在每章开始前清空
                if creation_mode == "批量创作" and clear_history and idx > 0:
                    editor.clear_history()
                    writer.clear_history()
                    st.info("🔄 已清空AI对话历史")

                # 创建章节容器
                with st.container():
                    st.markdown("---")
                    st.subheader(f"📖 第 {current_chapter} 章创作过程")

                    try:
                        content, success, summary = create_chapter(
                            editor,
                            writer,
                            current_chapter,
                            plot_outline,
                            character_settings,
                            world_settings,
                            user_suggestions,
                            settings_dir,
                            output_dir,
                            max_iterations
                        )

                        if success:
                            success_count += 1
                            st.success(f"✅ 第 {current_chapter} 章创作成功！")
                        else:
                            failed_chapters.append(current_chapter)
                            st.warning(f"⚠️ 第 {current_chapter} 章未通过最终审核")

                        # 显示章节内容和概要（折叠状态）
                        with st.expander(f"📄 查看第 {current_chapter} 章最终内容"):
                            st.write(content)

                        with st.expander(f"📋 查看第 {current_chapter} 章概要"):
                            st.write(summary)

                    except Exception as e:
                        failed_chapters.append(current_chapter)
                        st.error(f"❌ 第 {current_chapter} 章创作过程中出现错误：{str(e)}")
                        import traceback
                        st.code(traceback.format_exc())

            # 完成所有章节
            overall_progress.progress(1.0)
            overall_status.success(f"🎉 批量创作完成！")

            # 显示统计信息
            st.markdown("---")
            st.subheader("📊 创作统计")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("总章节数", total_chapters)
            with col2:
                st.metric("成功通过审核", success_count, delta=f"{success_count/total_chapters*100:.1f}%")
            with col3:
                st.metric("未通过审核", len(failed_chapters))

            if failed_chapters:
                st.warning(f"⚠️ 以下章节未通过最终审核：{', '.join(map(str, failed_chapters))}")
            else:
                st.success("✅ 所有章节都已通过审核！")

        else:
            # 单章节创作流程
            st.subheader(f"📖 第 {start_chapter} 章创作过程")

            try:
                content, success, summary = create_chapter(
                    editor,
                    writer,
                    start_chapter,
                    plot_outline,
                    character_settings,
                    world_settings,
                    user_suggestions,
                    settings_dir,
                    output_dir,
                    max_iterations
                )

                # 显示最终结果
                st.markdown("---")
                st.subheader("📄 最终内容")
                st.write(content)

                st.markdown("---")
                st.subheader("📋 本章概要")
                st.write(summary)

            except Exception as e:
                st.error(f"❌ 创作过程中出现错误：{str(e)}")
                import traceback
                st.code(traceback.format_exc())

with tab2:
    st.header("🎨 写手调试模式")
    st.markdown("""
    在这个模式下，你可以：
    - 直接测试不同模型的写作效果
    - 尝试不同temperature参数的影响
    - 快速验证prompt的有效性
    - 对比不同模型和参数的输出差异
    """)

    st.markdown("---")

    # 调试模式的配置区域
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🤖 模型配置")

        # API选择
        if not api_names:
            st.error("❌ 未找到可用API配置！")
            st.stop()

        debug_writer_api = st.selectbox(
            "选择API",
            api_names,
            key="debug_writer_api",
            help="选择要测试的API服务"
        )

        # 模型选择
        if debug_writer_api:
            with st.spinner(f"正在获取 {debug_writer_api} 的模型列表..."):
                debug_writer_models = config_manager.get_available_models(debug_writer_api)

            if debug_writer_models:
                debug_writer_model = st.selectbox(
                    "选择模型",
                    debug_writer_models,
                    key="debug_writer_model",
                    help="选择要测试的具体模型"
                )
            else:
                st.error(f"无法获取 {debug_writer_api} 的模型列表")
                debug_writer_model = None

        # Temperature设置
        debug_temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=2.0,
            value=0.8,
            step=0.1,
            key="debug_temperature",
            help="控制输出的随机性和创造性"
        )

        # 如果选择的是doubao-seed模型，显示thinking_mode选项
        if 'debug_writer_model' in locals() and debug_writer_model and debug_writer_model.startswith("doubao-seed"):
            debug_thinking_mode = st.selectbox(
                "Thinking Mode",
                ["no-think", "think-low", "think-medium", "think-high"],
                index=2,
                key="debug_thinking_mode",
                help="控制豆包模型的思考深度"
            )
        else:
            debug_thinking_mode = None

        st.info(f"🌡️ 当前Temperature: {debug_temperature}")

        # 显示temperature说明
        if debug_temperature < 0.5:
            st.caption("📌 当前设置：保守稳定，输出可预测")
        elif debug_temperature < 1.0:
            st.caption("📌 当前设置：平衡创造性和稳定性")
        else:
            st.caption("📌 当前设置：高创造性，输出多样化")

    with col2:
        st.subheader("📊 当前配置")
        st.info(f"""
        **API**: {debug_writer_api if debug_writer_api else '未选择'}

        **模型**: {debug_writer_model if 'debug_writer_model' in locals() and debug_writer_model else '未选择'}

        **Temperature**: {debug_temperature}
        """)

    st.markdown("---")

    # Prompt输入区域
    st.subheader("✏️ 输入Prompt")

    # 提供一些示例prompt
    with st.expander("💡 查看Prompt示例"):
        st.markdown("""
        **示例1 - 场景描写**：
        ```
        请描写一个古代江南小镇的清晨场景，要求：
        1. 突出烟雨蒙蒙的氛围
        2. 描写早起的居民活动
        3. 字数200字左右
        ```

        **示例2 - 人物对话**：
        ```
        创作一段两位武侠人物在竹林中相遇的对话，要求：
        1. 体现人物性格差异
        2. 暗含剑拔弩张的氛围
        3. 对话简洁有力
        ```

        **示例3 - 情节发展**：
        ```
        续写以下情节：主角发现了隐藏在古籍中的线索，正要离开藏书阁时，听到身后传来脚步声...
        要求：制造悬念，推动情节发展，300字左右。
        ```
        """)

    user_prompt = st.text_area(
        "输入你的Prompt",
        height=200,
        placeholder="在这里输入你想让写手生成的内容提示...\n例如：请创作一段主角在森林中迷路的场景描写，要求突出环境的神秘和主角的焦虑，200字左右。",
        key="debug_user_prompt"
    )

    # 生成按钮
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        generate_button = st.button("🚀 生成内容", type="primary", use_container_width=True)
    with col2:
        clear_button = st.button("🗑️ 清空结果", use_container_width=True)
    with col3:
        if st.button("📋 复制配置", use_container_width=True):
            st.session_state['copy_to_main'] = True
            st.success("✅ 配置已复制到主创作页面！")

    # 清空结果
    if clear_button:
        if 'debug_results' in st.session_state:
            del st.session_state['debug_results']
        st.rerun()

    # 生成内容
    if generate_button:
        if not user_prompt:
            st.error("❌ 请输入Prompt")
        elif not debug_writer_model:
            st.error("❌ 请选择模型")
        else:
            st.markdown("---")
            st.subheader("📝 生成结果")

            # 获取API配置
            debug_writer_config = config_manager.get_api_config(debug_writer_api)

            # 初始化写手
            with st.spinner("🤖 正在初始化写手..."):
                debug_writer = WriterAgent(
                    debug_writer_config,
                    debug_writer_model,
                    debug_temperature,
                    thinking_mode=debug_thinking_mode if 'debug_thinking_mode' in locals() else None
                )

            # 创建thinking和content显示区域
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**🧠 AI思考过程**")
                thinking_area = st.empty()

            with col2:
                st.markdown("**📝 生成内容**")
                content_area = st.empty()

            # 调用写手生成
            try:
                result = debug_writer.chat_stream(
                    user_prompt,
                    debug_writer.system_prompt,
                    thinking_placeholder=thinking_area,
                    content_placeholder=content_area
                )

                # 保存结果到session state
                if 'debug_results' not in st.session_state:
                    st.session_state['debug_results'] = []

                st.session_state['debug_results'].append({
                    'api': debug_writer_api,
                    'model': debug_writer_model,
                    'temperature': debug_temperature,
                    'prompt': user_prompt,
                    'result': result,
                    'timestamp': __import__('datetime').datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })

                # 显示完整结果
                st.markdown("---")
                st.subheader("✅ 生成完成")

                with st.expander("📄 查看完整内容", expanded=True):
                    st.markdown(result)

                # 统计信息
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("字数", len(result))
                with col2:
                    st.metric("段落数", result.count('\n\n') + 1)
                with col3:
                    # 下载按钮
                    st.download_button(
                        "⬇️ 下载结果",
                        result,
                        file_name=f"debug_output_{__import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain"
                    )

            except Exception as e:
                st.error(f"❌ 生成过程中出现错误：{str(e)}")
                import traceback
                st.code(traceback.format_exc())

    # 显示历史记录
    if 'debug_results' in st.session_state and st.session_state['debug_results']:
        st.markdown("---")
        st.subheader("📚 测试历史")

        for idx, record in enumerate(reversed(st.session_state['debug_results'])):
            with st.expander(f"#{len(st.session_state['debug_results']) - idx} - {record['timestamp']} - {record['model']} (T={record['temperature']})"):
                st.markdown(f"**配置**：{record['api']} / {record['model']} / Temperature: {record['temperature']}")
                st.markdown(f"**Prompt**：")
                st.text(record['prompt'])
                st.markdown(f"**结果**：")
                st.markdown(record['result'])

                col1, col2 = st.columns(2)
                with col1:
                    st.download_button(
                        "⬇️ 下载",
                        record['result'],
                        file_name=f"debug_{idx}.txt",
                        key=f"download_{idx}"
                    )
                with col2:
                    if st.button("🗑️ 删除", key=f"delete_{idx}"):
                        st.session_state['debug_results'].remove(record)
                        st.rerun()

with tab3:
    st.header("📚 已创作章节")

    # 获取输出目录
    current_output_dir = user_settings.get_output_dir()
    output_path = Path(current_output_dir)

    # 列出所有章节文件
    if output_path.exists():
        chapter_files = sorted(output_path.glob("chapter_*.txt"))
    else:
        chapter_files = []
    
    if not chapter_files:
        st.info("还没有已创作的章节。请前往「创作」标签页开始创作！")
    else:
        # 按章节分组
        chapters = {}
        for file in chapter_files:
            # 解析文件名: chapter_1_v0.txt 或 chapter_1_final.txt
            parts = file.stem.split('_')
            if len(parts) < 2:
                continue  # 跳过格式不正确的文件

            chapter_num = parts[1]

            # 解析版本号或final标记
            if len(parts) >= 3:
                version_part = parts[2]
                if version_part == "final":
                    version = "final"
                elif version_part.startswith('v'):
                    version = version_part[1:]  # 去掉 'v' 前缀
                else:
                    version = "0"
            else:
                version = "0"

            if chapter_num not in chapters:
                chapters[chapter_num] = []
            chapters[chapter_num].append((version, file))

        # 显示章节
        for chapter_num in sorted(chapters.keys(), key=int):
            versions = chapters[chapter_num]

            # 对版本进行排序：final 排在最前面，数字版本按降序排列
            def version_sort_key(item):
                ver = item[0]
                if ver == "final":
                    return (0, 0)  # final 优先级最高
                try:
                    return (1, -int(ver))  # 数字版本按降序（负数实现降序）
                except ValueError:
                    return (2, 0)  # 无法解析的版本放在最后

            versions = sorted(versions, key=version_sort_key)

            with st.expander(f"📖 第 {chapter_num} 章 共 {len(versions)} 个版本"):
                # 选择版本
                version_labels = []
                for ver, _ in versions:
                    if ver == "final":
                        version_labels.append("最终版本 (final)")
                    else:
                        version_labels.append(f"第 {int(ver) + 1} 稿")

                selected_version = st.selectbox(
                    "选择版本",
                    range(len(versions)),
                    format_func=lambda i: version_labels[i],
                    key=f"version_select_{chapter_num}"
                )
                
                # 读取并显示内容
                version_file = versions[selected_version][1]
                with open(version_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                st.markdown(f"**文件**: `{version_file.name}`")
                st.markdown("---")
                st.write(content)
                
                # 按钮区域
                col1, col2 = st.columns(2)

                with col1:
                    # 下载按钮
                    st.download_button(
                        "⬇️ 下载本章",
                        content,
                        file_name=version_file.name,
                        mime="text/plain",
                        key=f"download_{chapter_num}_{selected_version}"
                    )

                with col2:
                    # 重新生成概要按钮
                    if st.button(
                        "🔄 重新生成概要",
                        key=f"regenerate_summary_{chapter_num}",
                        help="主编将读取chapter_N_final.txt文件重新生成本章概要"
                    ):
                        # 检查是否已配置主编
                        if 'editor_model' not in locals() or not editor_model:
                            st.error("❌ 请先在侧边栏配置主编模型")
                        elif not settings_dir:
                            st.error("❌ 请先在侧边栏配置设定文件目录")
                        else:
                            # 检查final文件是否存在
                            final_file_path = output_path / f"chapter_{chapter_num}_final.txt"

                            if not final_file_path.exists():
                                st.error(f"❌ 未找到文件：chapter_{chapter_num}_final.txt\n\n请先手动修改章节并保存为final版本")
                            else:
                                try:
                                    # 读取final文件内容
                                    with st.spinner(f"📖 正在读取第{chapter_num}章final版本..."):
                                        with open(final_file_path, 'r', encoding='utf-8') as f:
                                            final_content = f.read()

                                    # 读取设定文件
                                    with st.spinner("📖 正在读取设定文件..."):
                                        plot_outline = read_file(file_paths['plot_outline'])
                                        character_settings = read_file(file_paths['characters'])
                                        world_settings = read_file(file_paths['worldview'])

                                    # 初始化主编
                                    with st.spinner("🤖 正在初始化主编..."):
                                        editor_config = config_manager.get_api_config(editor_api)
                                        temp_editor = EditorAgent(editor_config, editor_model, editor_temperature)

                                    # 生成概要
                                    with st.spinner(f"📝 主编正在重新生成第{chapter_num}章概要..."):
                                        new_summary = temp_editor.generate_chapter_summary(
                                            final_content,
                                            plot_outline,
                                            character_settings,
                                            world_settings,
                                            int(chapter_num)
                                        )

                                    # 更新历史记录
                                    update_chapter_summary(settings_dir, int(chapter_num), new_summary)

                                    st.success(f"✅ 第{chapter_num}章概要已重新生成并保存到history.json")

                                    # 显示新概要
                                    st.markdown("---")
                                    st.markdown("**📋 新生成的概要：**")
                                    st.info(new_summary)

                                except Exception as e:
                                    st.error(f"❌ 生成概要时出现错误：{str(e)}")
                                    import traceback
                                    st.code(traceback.format_exc())

with tab3:
    st.header("ℹ️ 使用说明")
    
    st.markdown("### 🎯 功能介绍")
    st.write("本工具是一个基于双AI助手协作的智能写作系统，包含：")
    st.write("- **主编AI**：负责生成写作提示、审查内容、提供修改意见")
    st.write("- **写手AI**：负责根据提示创作内容、根据反馈修改内容")
    st.write("- **支持不同模型**：主编和写手可以使用不同的AI模型")
    
    st.markdown("### 📝 使用步骤")
    st.write("**1. 配置API密钥**")
    st.write("   - 编辑项目根目录下的 `.key_env` 文件")
    st.write("   - 按格式添加你的API密钥和配置")
    st.write("   - 支持多个不同的API服务")
    
    st.write("**2. 准备设定文件**")
    st.write("   创建一个目录（例如：`/home/user/novel_settings/`），在其中放置以下三个文件：")
    st.write(f"   - `{PLOT_OUTLINE_FILE}`: 剧情提纲")
    st.write(f"   - `{CHARACTER_SETTINGS_FILE}`: 人物设定")
    st.write(f"   - `{WORLD_SETTINGS_FILE}`: 世界观设定")
    
    st.write("**3. 选择模型**")
    st.write("   - 在侧边栏分别为主编和写手选择API和具体模型")
    st.write("   - 系统会自动查询可用模型列表")
    st.write("   - 可以为主编和写手选择不同的模型")
    
    st.write("**4. 开始创作**")
    st.write("   - 输入设定文件目录路径")
    st.write("   - 指定章节编号")
    st.write("   - （可选）添加创作建议")
    st.write("   - 点击「开始创作」按钮")
    
    st.markdown("### ⚙️ 配置文件格式")
    st.code("""[OpenAI]
API_KEY=sk-your-api-key-here
API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4

[DeepSeek]
API_KEY=sk-your-deepseek-key
API_BASE=https://api.deepseek.com/v1

[本地Ollama]
API_KEY=ollama
API_BASE=http://localhost:11434/v1""", language="ini")
    
    st.markdown("### 💡 提示")
    st.write("- 主编建议使用更强大的模型（如GPT-4）以确保审查质量")
    st.write("- 写手可以使用性价比更高的模型（如GPT-3.5或DeepSeek）")
    st.write("- 确保设定文件内容详细准确")
    st.write("- 每次迭代都会保存，可以查看创作过程")
    
    st.markdown("### 📁 目录结构示例")
    st.code("""/home/user/novel_settings/
├── plot_outline.txt    # 剧情提纲
├── characters.txt      # 人物设定
└── worldview.txt       # 世界观设定""", language="text")
    
    st.markdown("### 🐛 常见问题")
    with st.expander("Q: 无法获取模型列表？"):
        st.write("A: 请检查API密钥是否正确，网络连接是否正常。某些API服务可能不支持列出模型，系统会使用配置文件中的默认模型。")
    
    with st.expander("Q: 文件验证失败？"):
        st.write("A: 确保目录中包含三个必需的文件，文件名必须完全匹配。")
    
    with st.expander("Q: 如何选择合适的模型组合？"):
        st.write("A: 推荐主编使用GPT-4等高级模型，写手使用GPT-3.5-turbo或DeepSeek等高性价比模型。")

# 页脚
st.markdown("---")
st.markdown('<div style="text-align: center; color: #666;"><p>AI写作工具 v2.0 | 双AI协作·多模型支持</p></div>', unsafe_allow_html=True)

