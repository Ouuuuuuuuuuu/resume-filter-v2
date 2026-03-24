"""
智能简历筛选系统 v2.0
集成文件名解码、多路 OCR、失败处理
"""
import streamlit as st
import pandas as pd
import asyncio
import nest_asyncio
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from file_parser import parse_single_file, extract_archive_files, ParseResult
from ocr_manager import OCRManager
from filename_decoder import decode_filename
from utils import (
    create_failed_files_zip,
    create_failed_list_excel,
    create_summary_excel,
    format_file_size,
    calculate_statistics
)

# 应用 nest_asyncio
nest_asyncio.apply()

# ============================
# 页面配置
# ============================
st.set_page_config(
    page_title="智能简历筛选系统 v2.0",
    layout="wide",
    page_icon="📄",
    initial_sidebar_state="expanded"
)

# ============================
# Session State 初始化
# ============================
def init_session_state():
    """初始化 session state"""
    defaults = {
        'uploaded_files_queue': [],
        'processing': False,
        'final_results': [],
        'failed_files': [],
        'need_review': [],
        'processing_complete': False,
        'use_ocr': False,
        'target_city': '',
        'max_workers': 20,
        'api_timeout': 60,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

init_session_state()

# ============================
# API 配置
# ============================
@st.cache_resource
def get_api_key():
    """获取 API Key"""
    try:
        return st.secrets["SILICONFLOW_API_KEY"]
    except:
        return None

# ============================
# 侧边栏配置
# ============================
with st.sidebar:
    st.header("⚙️ 系统配置")
    
    # API Key 检查
    api_key = get_api_key()
    if not api_key:
        st.error("🔐 未配置 API Key")
        api_key_input = st.text_input(
            "输入 SiliconFlow API Key",
            type="password",
            help="用于 DeepSeek OCR 和简历分析"
        )
        if api_key_input:
            api_key = api_key_input
            st.success("✅ API Key 已设置（仅当前会话有效）")
    else:
        st.success("✅ API Key 已配置")
    
    st.divider()
    
    # OCR 设置
    st.subheader("🔍 OCR 设置")
    use_ocr = st.checkbox(
        "启用 OCR（识别图片型 PDF/DOC）",
        value=st.session_state.use_ocr,
        help="自动尝试 DeepSeek → Paddle → Tesseract 三级降级"
    )
    st.session_state.use_ocr = use_ocr
    
    if use_ocr and api_key:
        ocr_manager = OCRManager(api_key=api_key)
        available = ocr_manager.get_available_engines()
        st.info(f"可用 OCR 引擎: {', '.join(available)}")
    
    st.divider()
    
    # 目标城市
    target_city = st.text_input(
        "🎯 目标城市（可选）",
        value=st.session_state.target_city,
        placeholder="如：北京、上海",
        help="匹配该城市的候选人将获得加分"
    )
    st.session_state.target_city = target_city
    
    # 性能配置
    st.subheader("⚡ 性能配置")
    col1, col2 = st.columns(2)
    with col1:
        max_workers = st.number_input(
            "并发数",
            min_value=1,
            max_value=50,
            value=st.session_state.max_workers
        )
        st.session_state.max_workers = max_workers
    with col2:
        api_timeout = st.number_input(
            "API 超时(秒)",
            min_value=10,
            max_value=300,
            value=st.session_state.api_timeout
        )
        st.session_state.api_timeout = api_timeout

# ============================
# 主界面
# ============================
st.title("📄 智能简历筛选系统 v2.0")
st.caption("🚀 支持乱码文件名解码 | 🔍 多路 OCR 自动降级 | 📦 失败文件打包下载")

# ============================
# 文件上传区
# ============================
st.header("📁 文件上传")

col1, col2 = st.columns(2)

with col1:
    # 简历文件上传
    uploaded_files = st.file_uploader(
        "上传简历文件（PDF/DOCX/DOC）",
        type=['pdf', 'docx', 'doc'],
        accept_multiple_files=True,
        help="支持多选，文件名乱码会自动解码"
    )

with col2:
    # 压缩包上传
    archive_files = st.file_uploader(
        "上传压缩包（ZIP/RAR/7Z）",
        type=['zip', 'rar', '7z'],
        accept_multiple_files=True,
        help="自动解压并解码文件名"
    )

# 处理上传的文件
new_count = 0
existing_names = [f.get('original_name', f.get('name', '')) for f in st.session_state.uploaded_files_queue]

if uploaded_files:
    for f in uploaded_files:
        if f.name not in existing_names:
            # 尝试解码文件名
            decoded_name = decode_filename(f.name)
            st.session_state.uploaded_files_queue.append({
                'name': decoded_name,
                'original_name': f.name,
                'bytes': f.read()
            })
            new_count += 1

if archive_files:
    for archive in archive_files:
        extracted = extract_archive_files(archive.read(), archive.name)
        for ef in extracted:
            if ef['original_name'] not in existing_names:
                st.session_state.uploaded_files_queue.append(ef)
                new_count += 1

if new_count > 0:
    st.success(f"✅ 新增 {new_count} 个文件，队列共 {len(st.session_state.uploaded_files_queue)} 个")

# 显示待处理文件队列
if st.session_state.uploaded_files_queue:
    with st.expander(f"📋 待处理文件列表 ({len(st.session_state.uploaded_files_queue)} 个)", expanded=True):
        # 显示文件名解码前后对比
        data = []
        for f in st.session_state.uploaded_files_queue:
            original = f.get('original_name', f.get('name', ''))
            decoded = f.get('name', '')
            size = format_file_size(len(f.get('bytes', b'')))
            
            if original != decoded:
                data.append({
                    '原始文件名（乱码）': original[:50] + ('...' if len(original) > 50 else ''),
                    '解码后文件名': decoded[:50] + ('...' if len(decoded) > 50 else ''),
                    '大小': size
                })
            else:
                data.append({
                    '原始文件名（乱码）': '-',
                    '解码后文件名': decoded[:60] + ('...' if len(decoded) > 60 else ''),
                    '大小': size
                })
        
        st.dataframe(data, use_container_width=True, hide_index=True)
    
    if st.button("🗑️ 清空队列", type="secondary"):
        st.session_state.uploaded_files_queue = []
        st.rerun()

st.divider()

# ============================
# 开始处理
# ============================
st.header("▶️ 开始处理")

if not st.session_state.uploaded_files_queue:
    st.warning("⚠️ 请先上传简历文件")
    start_btn = st.button("🚀 开始批量解析", type="primary", disabled=True)
elif not api_key:
    st.error("⚠️ 请先配置 API Key")
    start_btn = st.button("🚀 开始批量解析", type="primary", disabled=True)
else:
    file_count = len(st.session_state.uploaded_files_queue)
    st.info(f"✅ 就绪：{file_count} 个文件待处理 | 预计时间：{max(5, file_count * 2)}-{max(10, file_count * 4)} 秒")
    start_btn = st.button("🚀 开始批量解析", type="primary")

# ============================
# 处理逻辑
# ============================
async def process_all_files(uploaded_items: list, api_key: str) -> dict:
    """处理所有文件"""
    total_files = len(uploaded_items)
    
    results = {
        'parsed_results': [],
        'failed_files': [],
        'api_results': [],
        'final_results': [],
        'need_review': []
    }
    
    # 初始化 OCR 管理器
    ocr_manager = OCRManager(api_key=api_key) if st.session_state.use_ocr else None
    
    # 阶段 1: 文件解析
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    status_text.text("📖 正在解析文件...")
    
    for i, item in enumerate(uploaded_items):
        progress = (i + 1) / total_files
        progress_bar.progress(progress, text=f"解析文件 {i+1}/{total_files}: {item['name'][:30]}...")
        
        result = await parse_single_file(
            item,
            ocr_manager=ocr_manager,
            use_ocr=st.session_state.use_ocr
        )
        
        if result.error:
            results['failed_files'].append({
                'name': result.decoded_name,
                'original_name': result.original_name,
                'bytes': item['bytes'],
                'error': result.error
            })
            st.write(f"❌ 解析失败: {result.decoded_name} - {result.error}")
        else:
            results['parsed_results'].append(result)
            ocr_info = f" (OCR: {result.ocr_engine})" if result.ocr_engine else ""
            st.write(f"✓ 解析成功: {result.decoded_name} ({len(result.content)} 字符){ocr_info}")
    
    progress_bar.empty()
    status_text.empty()
    
    # 显示解析统计
    st.write(f"📊 解析完成: 成功 {len(results['parsed_results'])}, 失败 {len(results['failed_files'])}")
    
    if not results['parsed_results']:
        st.error("❌ 没有成功解析的文件")
        return results
    
    # 阶段 2: AI 分析
    # 这里可以添加 DeepSeek API 分析逻辑
    # 为简化，先直接使用解析结果
    
    for parsed in results['parsed_results']:
        row = {
            '文件名': parsed.decoded_name,
            '处理状态': '成功',
            '内容预览': parsed.content[:200] + '...' if len(parsed.content) > 200 else parsed.content,
            '字符数': len(parsed.content),
            'OCR引擎': parsed.ocr_engine or '-',
            '解析耗时': f"{parsed.parse_time:.2f}s"
        }
        results['final_results'].append(row)
    
    return results

# 执行处理
if start_btn and st.session_state.uploaded_files_queue and api_key:
    items_to_process = st.session_state.uploaded_files_queue.copy()
    st.session_state.uploaded_files_queue = []
    
    with st.spinner("处理中..."):
        results = asyncio.run(process_all_files(items_to_process, api_key))
    
    st.session_state.final_results = results['final_results']
    st.session_state.failed_files = results['failed_files']
    st.session_state.processing_complete = True
    
    st.success(f"🎉 处理完成！成功: {len(results['final_results'])}, 失败: {len(results['failed_files'])}")
    st.rerun()

# ============================
# 结果展示与导出
# ============================
if st.session_state.final_results:
    st.divider()
    st.header("📊 处理结果")
    
    # 统计卡片
    stats = calculate_statistics(st.session_state.final_results)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("总文件数", stats['总数'])
    with col2:
        st.metric("解析成功", stats['成功'])
    with col3:
        st.metric("解析失败", stats['失败'])
    with col4:
        st.metric("成功率", stats['成功率'])
    
    # 成功结果表格
    if st.session_state.final_results:
        st.subheader("✅ 成功解析的文件")
        df = pd.DataFrame(st.session_state.final_results)
        st.dataframe(df, use_container_width=True, hide_index=True)
    
    # 失败文件处理
    if st.session_state.failed_files:
        st.subheader("❌ 解析失败的文件")
        
        # 显示失败列表
        failed_data = []
        for i, f in enumerate(st.session_state.failed_files, 1):
            failed_data.append({
                '序号': i,
                '文件名': f['name'],
                '文件大小': format_file_size(len(f['bytes'])),
                '失败原因': f['error']
            })
        
        failed_df = pd.DataFrame(failed_data)
        st.dataframe(failed_df, use_container_width=True, hide_index=True)
        
        # 下载按钮
        st.subheader("📦 失败文件下载")
        col1, col2 = st.columns(2)
        
        with col1:
            # 打包下载失败文件
            failed_zip = create_failed_files_zip(st.session_state.failed_files)
            st.download_button(
                label="⬇️ 下载失败文件 (ZIP)",
                data=failed_zip,
                file_name=f"失败文件_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
                mime="application/zip",
                use_container_width=True
            )
        
        with col2:
            # 下载失败名单 Excel
            failed_excel = create_failed_list_excel(st.session_state.failed_files)
            st.download_button(
                label="📋 下载失败名单 (Excel)",
                data=failed_excel,
                file_name=f"失败文件名单_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
    
    # 完整结果导出
    st.divider()
    st.subheader("📥 导出完整结果")
    
    summary_excel = create_summary_excel(
        st.session_state.final_results,
        st.session_state.failed_files,
        st.session_state.get('need_review', [])
    )
    
    st.download_button(
        label="📊 导出完整汇总 (Excel)",
        data=summary_excel,
        file_name=f"简历筛选结果_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )
