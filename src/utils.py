"""
工具函数模块
"""
import io
import zipfile
from datetime import datetime
from typing import List, Dict, Any

import pandas as pd


def create_failed_files_zip(failed_files: List[Dict]) -> bytes:
    """
    创建失败文件 ZIP 包
    
    Args:
        failed_files: 失败文件列表，每个元素为 {'name': str, 'bytes': bytes, 'error': str}
    
    Returns:
        ZIP 文件的 bytes
    """
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for i, file_info in enumerate(failed_files):
            file_name = file_info.get('name', f'unknown_{i}')
            file_bytes = file_info.get('bytes', b'')
            
            # 确保文件名合法
            safe_name = sanitize_filename(file_name)
            
            # 添加文件到 ZIP
            zf.writestr(f"failed_files/{safe_name}", file_bytes)
    
    zip_buffer.seek(0)
    return zip_buffer.getvalue()


def create_failed_list_excel(failed_files: List[Dict]) -> bytes:
    """
    创建失败名单 Excel
    
    Args:
        failed_files: 失败文件列表
    
    Returns:
        Excel 文件的 bytes
    """
    # 准备数据
    data = []
    for i, file_info in enumerate(failed_files, 1):
        data.append({
            '序号': i,
            '原始文件名': file_info.get('original_name', file_info.get('name', '')),
            '解码后文件名': file_info.get('name', ''),
            '文件大小(B)': len(file_info.get('bytes', b'')),
            '失败原因': file_info.get('error', '未知错误'),
            '建议操作': get_suggestion(file_info.get('error', ''))
        })
    
    df = pd.DataFrame(data)
    
    # 导出为 Excel
    excel_buffer = io.BytesIO()
    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='失败文件列表')
        
        # 调整列宽
        worksheet = writer.sheets['失败文件列表']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 80)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    excel_buffer.seek(0)
    return excel_buffer.getvalue()


def create_summary_excel(
    final_results: List[Dict],
    failed_files: List[Dict],
    need_review: List[Dict]
) -> bytes:
    """
    创建完整的结果汇总 Excel
    
    包含三个工作表：
    1. 成功解析结果
    2. 失败文件列表
    3. 需复核名单
    """
    excel_buffer = io.BytesIO()
    
    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
        # 工作表 1: 成功解析结果
        if final_results:
            df_success = pd.DataFrame(final_results)
            df_success.to_excel(writer, index=False, sheet_name='解析结果')
            _adjust_column_width(writer.sheets['解析结果'])
        
        # 工作表 2: 失败文件列表
        if failed_files:
            df_failed = pd.DataFrame([
                {
                    '序号': i,
                    '文件名': f.get('name', ''),
                    '原始文件名': f.get('original_name', ''),
                    '文件大小(B)': len(f.get('bytes', b'')),
                    '失败原因': f.get('error', ''),
                    '建议操作': get_suggestion(f.get('error', ''))
                }
                for i, f in enumerate(failed_files, 1)
            ])
            df_failed.to_excel(writer, index=False, sheet_name='失败文件')
            _adjust_column_width(writer.sheets['失败文件'])
        
        # 工作表 3: 需复核名单
        if need_review:
            df_review = pd.DataFrame(need_review)
            df_review.to_excel(writer, index=False, sheet_name='需复核')
            _adjust_column_width(writer.sheets['需复核'])
    
    excel_buffer.seek(0)
    return excel_buffer.getvalue()


def _adjust_column_width(worksheet, max_width: int = 80):
    """调整 Excel 列宽"""
    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, max_width)
        worksheet.column_dimensions[column_letter].width = adjusted_width


def sanitize_filename(filename: str) -> str:
    """清理文件名中的非法字符"""
    import re
    # Windows 非法字符: \ / : * ? " < > |
    illegal_chars = r'[\\/*?:"\u003c\u003e|]'
    cleaned = re.sub(illegal_chars, '_', filename)
    
    # 限制长度
    if len(cleaned) > 200:
        name, ext = split_filename(cleaned)
        cleaned = name[:195] + ext
    
    return cleaned


def split_filename(filename: str) -> tuple:
    """分割文件名和扩展名"""
    if '.' in filename:
        idx = filename.rfind('.')
        return filename[:idx], filename[idx:]
    return filename, ''


def get_suggestion(error_msg: str) -> str:
    """根据错误类型给出建议"""
    error_lower = error_msg.lower()
    
    if '文本过短' in error_msg or 'too short' in error_lower:
        return "可能是扫描件/图片PDF，建议手动转换为可编辑PDF"
    elif 'unsupported' in error_lower or '不支持的文件类型' in error_msg:
        return "请将文件转换为 PDF 或 DOCX 格式"
    elif 'password' in error_lower or '密码' in error_msg:
        return "文件已加密，请解密后重试"
    elif 'corrupt' in error_lower or 'damaged' in error_lower or '损坏' in error_msg:
        return "文件可能已损坏，请检查文件完整性"
    elif 'ocr' in error_lower:
        return "OCR 识别失败，建议手动输入或转换格式"
    else:
        return "建议转换为 DOCX 或 PDF 后重试"


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def calculate_statistics(results: List[Dict]) -> Dict[str, Any]:
    """计算处理统计信息"""
    total = len(results)
    success = len([r for r in results if r.get('处理状态') == '成功'])
    failed = len([r for r in results if r.get('处理状态') == '失败'])
    need_review = len([r for r in results if r.get('处理状态') == '需复核'])
    
    return {
        '总数': total,
        '成功': success,
        '失败': failed,
        '需复核': need_review,
        '成功率': f"{success / total * 100:.1f}%" if total > 0 else "0%"
    }
