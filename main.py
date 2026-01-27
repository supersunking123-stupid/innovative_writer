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

    # 步骤0: 读取历史章节概要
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
    content = writer.write_chapter(writer_prompt, chapter_num)
    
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
                content = writer.rewrite_chapter(content, feedback, chapter_num)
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
        else:
            st.error(f"无法获取 {editor_api} 的模型列表")
            editor_model = None
            editor_temperature = 0.7
    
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
        else:
            st.error(f"无法获取 {writer_api} 的模型列表")
            writer_model = None
            writer_temperature = 0.8
    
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
tab1, tab2, tab3 = st.tabs(["✍️ 创作", "📚 查看章节", "ℹ️ 使用说明"])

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
        "💡 创作建议（可选）",
        height=150,
        placeholder="在这里输入对本章的特殊要求、想法或建议...\n例如：本章要突出主角的内心矛盾，节奏要紧张..."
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
            user_settings.update(
                editor_api=editor_api,
                editor_model=editor_model,
                editor_temperature=editor_temperature,
                writer_api=writer_api,
                writer_model=writer_model,
                writer_temperature=writer_temperature,
                settings_dir=settings_dir,
                output_dir=output_dir,
                chapter_num=start_chapter,
                max_iterations=max_iterations
            )
        else:
            user_settings.update(
                editor_api=editor_api,
                editor_model=editor_model,
                editor_temperature=editor_temperature,
                writer_api=writer_api,
                writer_model=writer_model,
                writer_temperature=writer_temperature,
                settings_dir=settings_dir,
                output_dir=output_dir,
                start_chapter=start_chapter,
                end_chapter=end_chapter,
                max_iterations=max_iterations
            )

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
            editor = EditorAgent(editor_config, editor_model, editor_temperature)
            writer = WriterAgent(writer_config, writer_model, writer_temperature)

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
            # 解析文件名: chapter_1_v0.txt
            parts = file.stem.split('_')
            chapter_num = parts[1]
            version = parts[2][1:] if len(parts) > 2 else "0"
            
            if chapter_num not in chapters:
                chapters[chapter_num] = []
            chapters[chapter_num].append((version, file))
        
        # 显示章节
        for chapter_num in sorted(chapters.keys(), key=int):
            versions = sorted(chapters[chapter_num], key=lambda x: int(x[0]), reverse=True)
            
            with st.expander(f"📖 第 {chapter_num} 章 共 {len(versions)} 个版本"):
                # 选择版本
                selected_version = st.selectbox(
                    "选择版本",
                    range(len(versions)),
                    format_func=lambda i: f"第 {int(versions[i][0]) + 1} 稿",
                    key=f"version_select_{chapter_num}"
                )
                
                # 读取并显示内容
                version_file = versions[selected_version][1]
                with open(version_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                st.markdown(f"**文件**: `{version_file.name}`")
                st.markdown("---")
                st.write(content)
                
                # 下载按钮
                st.download_button(
                    "⬇️ 下载本章",
                    content,
                    file_name=version_file.name,
                    mime="text/plain",
                    key=f"download_{chapter_num}_{selected_version}"
                )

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

