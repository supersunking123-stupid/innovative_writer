import streamlit as st
import os
# 清理代理（可选）
for key in ['http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY']:
    os.environ.pop(key, None)
from pathlib import Path
from config_manager import ConfigManager
from ai_agents import EditorAgent, WriterAgent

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

# 创建输出目录
OUTPUT_DIR = Path("outputs/chapters")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 固定的文件名
PLOT_OUTLINE_FILE = "plot_outline.txt"
CHARACTER_SETTINGS_FILE = "characters.txt"
WORLD_SETTINGS_FILE = "worldview.txt"

def read_file(file_path: str) -> str:
    """读取文件内容"""
    try:
        if not os.path.exists(file_path):
            return f"错误：文件不存在 - {file_path}"
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"错误：读取文件失败 - {str(e)}"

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

def save_chapter(chapter_num: int, content: str, iteration: int = 0):
    """保存章节内容"""
    filename = f"chapter_{chapter_num}_v{iteration}.txt"
    filepath = OUTPUT_DIR / filename
    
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
    max_iterations: int = 5
):
    """创建章节 - 主编写手协作流程"""
    
    status_placeholder = st.empty()
    
    # 步骤1: 主编生成写作提示
    status_placeholder.info("📝 主编正在分析设定，生成写作提示...")
    writer_prompt = editor.generate_prompt_for_writer(
        plot_outline,
        character_settings,
        world_settings,
        user_suggestions,
        chapter_num
    )
    
    with st.expander("🎯 查看主编生成的写作提示词"):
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
            final_path = save_chapter(chapter_num, content, iteration)
            status_placeholder.success(f"🎉 第{chapter_num}章创作完成！已保存至：{final_path}")
            return content, True
        else:
            st.warning(f"⚠️ 主编要求修改 第{iteration + 1}次\n\n{feedback}")
            
            if iteration < max_iterations - 1:
                # 写手重写
                status_placeholder.info("🔄 写手正在根据反馈修改...")
                content = writer.rewrite_chapter(content, feedback, chapter_num)
                # 保存中间版本
                save_chapter(chapter_num, content, iteration)
            else:
                st.error(f"❌ 已达到最大迭代次数 {max_iterations}次，章节创作未通过最终审核。")
                # 保存最后版本
                final_path = save_chapter(chapter_num, content, iteration)
                status_placeholder.warning(f"⚠️ 第{chapter_num}章创作未完全通过审核，已保存最后版本至：{final_path}")
                return content, False
    
    return content, False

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
    editor_api = st.selectbox(
        "主编API",
        api_names,
        key="editor_api",
        help="选择主编使用的API服务"
    )
    
    # 获取主编可用模型
    if editor_api:
        with st.spinner(f"正在获取 {editor_api} 的模型列表..."):
            editor_models = config_manager.get_available_models(editor_api)
        
        if editor_models:
            editor_model = st.selectbox(
                "主编模型",
                editor_models,
                key="editor_model",
                help="选择主编使用的具体模型"
            )
        else:
            st.error(f"无法获取 {editor_api} 的模型列表")
            editor_model = None
    
    st.markdown("---")
    
    # 写手模型选择
    st.markdown("**写手模型**")
    writer_api = st.selectbox(
        "写手API",
        api_names,
        key="writer_api",
        help="选择写手使用的API服务"
    )
    
    # 获取写手可用模型
    if writer_api:
        with st.spinner(f"正在获取 {writer_api} 的模型列表..."):
            writer_models = config_manager.get_available_models(writer_api)
        
        if writer_models:
            writer_model = st.selectbox(
                "写手模型",
                writer_models,
                key="writer_model",
                help="选择写手使用的具体模型"
            )
        else:
            st.error(f"无法获取 {writer_api} 的模型列表")
            writer_model = None
    
    st.markdown("---")
    
    # 文件目录输入
    st.subheader("📁 设定文件目录")
    
    settings_dir = st.text_input(
        "设定文件目录",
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
    
    # 章节设置
    chapter_num = st.number_input(
        "章节编号",
        min_value=1,
        value=1,
        help="指定要创作的章节编号"
    )
    
    max_iterations = st.slider(
        "最大迭代次数",
        min_value=1,
        max_value=10,
        value=5,
        help="主编审查-写手修改的最大循环次数"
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
        
        if errors:
            for error in errors:
                st.error(f"❌ {error}")
            st.stop()
        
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
            editor = EditorAgent(editor_config, editor_model)
            writer = WriterAgent(writer_config, writer_model)
        
        st.success("✅ AI助手已就绪！")
        st.markdown("---")
        
        # 开始创作流程
        st.subheader(f"📖 第 {chapter_num} 章创作过程")
        
        try:
            content, success = create_chapter(
                editor,
                writer,
                chapter_num,
                plot_outline,
                character_settings,
                world_settings,
                user_suggestions,
                max_iterations
            )
            
            # 显示最终结果
            st.markdown("---")
            st.subheader("📄 最终内容")
            st.write(content)
            
        except Exception as e:
            st.error(f"❌ 创作过程中出现错误：{str(e)}")
            import traceback
            st.code(traceback.format_exc())

with tab2:
    st.header("📚 已创作章节")
    
    # 列出所有章节文件
    chapter_files = sorted(OUTPUT_DIR.glob("chapter_*.txt"))
    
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

